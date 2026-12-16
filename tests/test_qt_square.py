"""Tests for the Town Square's panel grid and Unlock Mode in the Qt main window, run offscreen."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from checks import present

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtWidgets import QApplication, QWidget
    from qt_fakes import qt_app

    from numbergoup.palette import DEFAULT_THEME
    from numbergoup.square.layout import PanelKind
    from numbergoup.ui_qt.square.grid import SPACING as GRID_SPACING
    from numbergoup.ui_qt.square.slot import PanelSlot, is_narrow
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from sealbox.keys import ScryptCost

from numbergoup.palette import Background, Highlight
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.square.layout import DEFAULT, LayoutError, Size
from numbergoup.square.stored import parse

CHEAP = ScryptCost(n=2**10)
PASSWORD = "correct horse"


def _no_room(*_args: object) -> None:
    raise LayoutError("There's no room left for that.")


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class SquareTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.store = ProfileStore(Path(self._dir.name), cost=CHEAP)
        database, _ = self.store.create("Jim", PASSWORD)
        self.profile_id = self.store.profiles()[0].id
        self.window = self.open(Book(database))

    def open(self, book: Book):  # type: ignore[no-untyped-def]
        from numbergoup.ui_qt.app import MainWindow

        window = MainWindow(book)
        window.resize(1900, 1000)
        window.show()
        self.app.processEvents()
        self.addCleanup(lambda: window.close() if window.isVisible() else None)
        return window

    def reopen(self):  # type: ignore[no-untyped-def]
        self.window.close()
        self.app.processEvents()
        return self.open(Book(self.store.unlock(self.profile_id, PASSWORD)))

    def slot(self, name: str):  # type: ignore[no-untyped-def]
        return present(self.window.panels).grid.slots[name]

    def test_a_new_profile_shows_the_default_layout(self) -> None:
        self.assertEqual(self.window.layout_shown, DEFAULT)
        for placement in DEFAULT:
            slot = self.slot(placement.name)
            self.assertTrue(slot.isVisible(), placement.name)
            self.assertFalse(slot.cover.isVisible(), "covers only in Unlock Mode")
        grid = present(self.window.panels).grid
        board, journal = self.slot("board").geometry(), self.slot("journal").geometry()
        self.assertLess(board.right(), journal.left(), "the board on the left, the journal right")
        stats = self.slot("stats").geometry()
        self.assertEqual((stats.top(), stats.left()), (0, 0), "the character, top left")
        board_of_quests = self.slot("quest-board").geometry()
        self.assertEqual(
            (board_of_quests.top(), board_of_quests.right()), (0, grid.width() - 1), "top right"
        )
        quests, calendar = self.slot("taproom").geometry(), self.slot("calendar").geometry()
        self.assertEqual(quests.right(), grid.width() - 1)
        self.assertLess(quests.bottom(), calendar.top(), "the Calendar below the rest")
        self.assertEqual((calendar.left(), calendar.bottom()), (0, grid.height() - 1))
        self.assertEqual(grid.rows, 5)

    def test_every_panel_sits_in_its_cells(self) -> None:
        grid = present(self.window.panels).grid
        for placement in self.window.layout_shown:
            self.assertEqual(grid.area(placement), self.slot(placement.name).geometry())
            middle = grid.mapToGlobal(grid.area(placement).center())
            self.assertIs(self.window.layout_shown.at(*grid.cell_at(middle)), placement)

    def test_a_narrow_window_stacks_the_panels_in_one_column(self) -> None:
        from numbergoup.ui_qt.square.grid import SPACING, STACK_BELOW

        grid = present(self.window.panels).grid
        self.window.resize(1100, 1000)  # two columns first
        self.app.processEvents()
        grid.setFixedWidth(STACK_BELOW - 100)  # a phone's width (offscreen windows can't
        self.app.processEvents()  # be made that narrow)
        self.assertLess(grid.width(), STACK_BELOW)
        self.assertTrue(grid.stacked)
        order = sorted(self.window.layout_shown, key=lambda p: (p.row, p.column))
        top = 0
        for placement in order:
            with self.subTest(panel=placement.name):
                rect = self.slot(placement.name).geometry()
                self.assertEqual((rect.x(), rect.y()), (0, top), "one under another")
                self.assertEqual(rect.width(), grid.width(), "the full width")
                rows = placement.size.rows
                self.assertEqual(rect.height(), rows * grid.row_height + (rows - 1) * SPACING)
                top += rect.height() + SPACING
        self.assertEqual(grid.height(), top - SPACING, "tall enough to scroll to the last")

        grid.set_unlocked(True)  # Unlock Mode shows the grid, so panels can still move
        self.assertFalse(grid.stacked)
        self.assertEqual(grid.columns, 2)
        first = order[1]
        self.assertEqual(self.slot(first.name).geometry(), grid.area(first))
        grid.set_unlocked(False)
        grid.setMinimumWidth(0)
        grid.setMaximumWidth(16777215)
        self.window.resize(1900, 1000)  # wide again: the grid comes back, four columns
        self.app.processEvents()
        self.assertFalse(grid.stacked)
        wide = present(self.window.layout_shown.get(first.name))
        self.assertEqual((grid.columns, self.slot(first.name).geometry()), (4, grid.area(wide)))

    def test_a_hidden_page_doesnt_hold_the_window_wide(self) -> None:
        pages = present(self.window.pages)
        panels = pages.currentWidget().minimumSizeHint().width()
        self.assertEqual(pages.minimumSizeHint().width(), panels)
        self.assertLess(panels, pages.calendar.minimumSizeHint().width(), "the calendar is wider")
        pages.show_page(pages.calendar)
        self.app.processEvents()
        self.assertEqual(pages.minimumSizeHint().width(), pages.calendar.minimumSizeHint().width())

    def test_rows_are_a_quarter_of_the_screen_and_the_grid_grows_to_scroll(self) -> None:
        grid = present(self.window.panels).grid
        view = grid.parentWidget().parentWidget()  # viewport, then the scroll area

        def check(rows: int, msg: str) -> None:
            screen = view.viewport().height()
            self.assertEqual(grid.rows, rows)
            self.assertAlmostEqual(
                grid.row_height, (screen - 3 * GRID_SPACING) / 4, delta=1, msg="four rows a screen"
            )
            self.assertEqual(
                grid.height(), rows * grid.row_height + (rows - 1) * GRID_SPACING, msg
            )

        check(5, "five rows")
        self.window.set_unlocked(True)
        self.window.square_layout.arranger.choose_size("budget", Size.LONG)  # a row taller
        self.app.processEvents()
        check(6, "taller: it scrolls")
        self.window.square_layout.arranger.choose_size("budget", Size.WIDE)
        self.app.processEvents()
        check(5, "the emptied row goes")

    def test_the_title_bar_fits_a_narrow_window(self) -> None:
        from PySide6.QtCore import QSize
        from PySide6.QtGui import QResizeEvent

        bar = self.window.title_bar
        bar.set_info("Friday 11 December · 1 done today")
        full = bar.needed(summary=True, names=True)
        no_summary = bar.needed(summary=False, names=True)
        symbols = bar.needed(summary=False, names=False)
        self.assertLess(symbols, no_summary)
        self.assertLess(no_summary, full)
        for width, summary, compact in (
            (full + 10, True, False),
            (no_summary + 10, False, False),
            (symbols + 10, False, True),
        ):
            with self.subTest(width=width):
                # The window may be hidden: tell the bar its new width directly.
                size = QSize(width, bar.height())
                QApplication.sendEvent(bar, QResizeEvent(size, bar.size()))
                self.assertEqual(bar.info.isVisibleTo(bar), summary)
                self.assertEqual(bar.compact, compact)
                if compact:
                    self.assertEqual(bar.records.text(), "◆")
                    self.assertIn("Records", bar.records.toolTip())
                    self.assertEqual(bar.records.accessibleName(), "Records")
                else:
                    self.assertIn("Records", bar.records.text())
        self.assertEqual(bar.minimumWidth(), symbols, "never narrower than its symbols")

    def test_unlock_mode_covers_the_panels_and_locking_saves(self) -> None:
        self.window.title_bar.unlock.click()
        self.assertTrue(self.window.unlocked)
        self.assertTrue(all(self.slot(p.name).cover.isVisible() for p in DEFAULT))
        self.assertIn("Lock layout", self.window.title_bar.unlock.text())
        self.assertTrue(self.window.title_bar.reset.isVisible())
        self.assertEqual(
            present(self.window.panels).grid.rows, 5, "no spare row until a panel is dragged"
        )

        self.window.square_layout.arranger.choose_size("stats", Size.SMALL)
        self.assertEqual(self.window.layout_shown.get("stats").size, Size.SMALL)
        self.assertEqual(self.book_setting(), "", "not saved until locked")
        self.window.title_bar.unlock.click()
        self.assertFalse(self.window.unlocked)
        self.assertFalse(self.slot("stats").cover.isVisible())
        self.assertEqual(present(parse(self.book_setting()).get("stats")).size, Size.SMALL)

        reopened = self.reopen()
        self.assertEqual(reopened.layout_shown.get("stats").size, Size.SMALL, "kept")

    def book_setting(self) -> str:
        return str(self.window.book.setting("tavern.layout", ""))

    def drag(
        self, name: str, onto: str | None = None, onto_cell: tuple[int, int] = (0, 0)
    ) -> None:
        grid, cover = present(self.window.panels).grid, self.slot(name).cover
        layout = self.window.layout_shown
        start = grid.mapToGlobal(
            grid.cell_rect(layout.get(name).column, layout.get(name).row).center()
        )
        if onto is not None:
            onto_cell = (layout.get(onto).column, layout.get(onto).row)
        target = grid.mapToGlobal(grid.cell_rect(*onto_cell).center())
        cover.drag_started.emit(start)
        cover.drag_moved.emit(target)
        cover.drag_ended.emit(target)

    def test_dropping_a_panel_on_another_trades_places_keeping_sizes(self) -> None:
        self.window.set_unlocked(True)
        self.drag("notes", onto="taproom")  # both 2x1
        layout = self.window.layout_shown
        self.assertEqual((layout.get("notes").column, layout.get("notes").row), (2, 3))
        self.assertEqual((layout.get("taproom").column, layout.get("taproom").row), (0, 3))

    def test_a_bigger_panel_traded_in_pushes_others_down(self) -> None:
        self.window.set_unlocked(True)
        self.drag("quest-board", onto="board")  # 2x1 onto 2x2
        layout = self.window.layout_shown
        self.assertEqual(layout.get("board").size, Size.SQUARE, "keeps its size")
        self.assertEqual((layout.get("board").column, layout.get("board").row), (2, 0))
        self.assertGreater(layout.rows, 4, "something was pushed below the screen")
        for placement in layout:  # and every panel is drawn where it is
            self.assertEqual(
                present(self.window.panels).grid.area(placement),
                self.slot(placement.name).geometry(),
            )

    def test_the_drop_outline_shows_where_it_lands(self) -> None:
        self.window.set_unlocked(True)
        grid, cover = present(self.window.panels).grid, self.slot("notes").cover
        notes = self.window.layout_shown.get("notes")
        cover.drag_started.emit(grid.mapToGlobal(grid.area(notes).center()))
        self.assertEqual(grid.rows, 6, "a spare row to drop into")
        cover.drag_moved.emit(grid.mapToGlobal(grid.cell_rect(0, 5).center()))
        self.assertTrue(grid._mark.isVisible() and grid._mark.fits)
        self.assertEqual(grid._mark.geometry(), grid.cell_rect(0, 5, 2, 1))
        cover.drag_ended.emit(grid.mapToGlobal(grid.cell_rect(0, 5).center()))
        self.assertEqual(self.window.layout_shown.get("notes").row, 5)
        self.assertEqual(grid.rows, 6, "its row stays; the spare one goes")

    def test_dragging_the_corner_snaps_to_a_size(self) -> None:
        self.window.set_unlocked(True)
        grid, grip = present(self.window.panels).grid, self.slot("stats").cover.grip
        self.assertTrue(grip.isVisible())
        grip.started.emit()
        grip.moved.emit(grid.mapToGlobal(grid.cell_rect(1, 0).center()))
        grip.ended.emit(grid.mapToGlobal(grid.cell_rect(1, 0).center()))
        self.assertEqual(self.window.layout_shown.get("stats").size, Size.WIDE)
        grip.started.emit()
        grip.ended.emit(grid.mapToGlobal(grid.cell_rect(0, 0).center()))
        self.assertEqual(self.window.layout_shown.get("stats").size, Size.SMALL)
        grip.started.emit()
        grip.ended.emit(grid.mapToGlobal(grid.cell_rect(0, 1).center()))
        self.assertEqual(self.window.layout_shown.get("stats").size, Size.LONG)
        self.assertEqual(grid.rows, self.window.layout_shown.rows, "no spare row once let go")

    def test_a_real_mouse_drag_moves_a_panel_and_a_click_doesnt(self) -> None:
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtTest import QTest

        self.window.set_unlocked(True)
        grid, cover = present(self.window.panels).grid, self.slot("notes").cover
        before = self.window.layout_shown.get("notes")
        QTest.mouseClick(cover, Qt.MouseButton.LeftButton, pos=QPoint(20, 20))
        QTest.mouseClick(cover, Qt.MouseButton.RightButton, pos=QPoint(20, 20))
        self.assertEqual(self.window.layout_shown.get("notes"), before, "a click isn't a drag")
        drop = cover.mapFromGlobal(grid.mapToGlobal(grid.cell_rect(0, 5).center()))
        QTest.mousePress(cover, Qt.MouseButton.LeftButton, pos=QPoint(20, 20))
        QTest.mouseMove(cover, QPoint(22, 21))  # under the threshold: not yet a drag
        self.assertEqual(grid.rows, 5)
        QTest.mouseMove(cover, drop)
        self.assertEqual(grid.rows, 6, "dragging: a spare row to drop into")
        QTest.mouseRelease(cover, Qt.MouseButton.LeftButton, pos=drop)
        self.assertEqual(self.window.layout_shown.get("notes").row, 5)

    def test_a_real_mouse_drag_on_the_corner_resizes(self) -> None:
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtTest import QTest

        self.window.set_unlocked(True)
        grid, grip = present(self.window.panels).grid, self.slot("stats").cover.grip
        target = grip.mapFromGlobal(grid.mapToGlobal(grid.cell_rect(1, 0).center()))
        QTest.mouseMove(grip, target)  # not pressed: nothing happens
        QTest.mousePress(grip, Qt.MouseButton.LeftButton, pos=QPoint(4, 4))
        QTest.mouseMove(grip, target)
        QTest.mouseRelease(grip, Qt.MouseButton.LeftButton, pos=target)
        QTest.mouseRelease(grip, Qt.MouseButton.LeftButton, pos=target)  # a stray release
        self.assertEqual(self.window.layout_shown.get("stats").size, Size.WIDE)

    def test_places_that_dont_fit_are_outlined_and_refused(self) -> None:
        self.window.set_unlocked(True)
        grid, cover = present(self.window.panels).grid, self.slot("board").cover
        daily = self.window.layout_shown
        start = grid.mapToGlobal(grid.area(daily.get("board")).center())
        far_right = grid.mapToGlobal(grid.cell_rect(3, 1).center())
        cover.drag_moved.emit(far_right)  # not dragging yet: ignored
        cover.drag_started.emit(start)
        with mock.patch("numbergoup.ui_qt.square.arranger.move", side_effect=_no_room):
            cover.drag_moved.emit(far_right)
            self.assertTrue(grid._mark.isVisible())
            self.assertFalse(grid._mark.fits)
            with mock.patch("numbergoup.ui_qt.main_window.layout.QApplication.beep"):
                cover.drag_ended.emit(far_right)
        self.assertIn("no room", self.window._status.text())
        self.assertEqual(self.window.layout_shown, daily)
        grip = self.slot("stats").cover.grip
        grip.started.emit()
        with mock.patch("numbergoup.ui_qt.square.arranger.resize", side_effect=_no_room):
            grip.moved.emit(grid.mapToGlobal(grid.cell_rect(3, 3).center()))
            self.assertFalse(grid._mark.fits)

    def test_no_room_left_is_refused_with_a_reason(self) -> None:
        self.window.set_unlocked(True)
        with (
            mock.patch("numbergoup.square.layout.MAX_ROWS", 4),  # a grid that can't grow
            mock.patch("numbergoup.square.arrange.MAX_ROWS", 4),
            mock.patch("numbergoup.ui_qt.main_window.layout.QApplication.beep"),
        ):
            self.window.square_layout.arranger.choose_size("notes", Size.BANNER)
        self.assertIn("no room left", self.window._status.text())
        self.assertEqual(self.window.layout_shown.get("notes").size, Size.WIDE)

    def test_the_size_picker_names_each_size_with_a_picture(self) -> None:
        self.window.set_unlocked(True)
        cover = self.slot("notes").cover
        self.assertIn("Wide · 2×1", cover.size_button.text())
        cover.size_menu.aboutToShow.emit()
        actions = cover.size_menu.actions()
        self.assertEqual(
            [a.text() for a in actions],
            ["Small · 1×1", "Wide · 2×1", "Long · 1×2", "Banner · 4×1", "Square · 2×2"],
        )
        self.assertTrue(all(a.isEnabled() and not a.icon().isNull() for a in actions))
        self.assertEqual([a.isChecked() for a in actions], [False, True, False, False, False])

    def test_a_narrow_window_has_a_two_column_layout_of_its_own(self) -> None:
        from numbergoup.ui_qt.main_window.layout import LAYOUT_SETTING, NARROW_SETTING

        grid = present(self.window.panels).grid
        wide = self.window.layout_shown
        self.window.resize(1100, 1000)  # snapped to half a screen
        self.app.processEvents()
        narrow = self.window.layout_shown
        self.assertEqual((grid.columns, narrow.columns), (2, 2))
        self.assertEqual([p.name for p in narrow], [p.name for p in wide], "every panel, in order")
        self.assertTrue(all(p.size.columns <= 2 for p in narrow), "none wider than the grid")
        self.window.set_unlocked(True)
        arranger = self.window.square_layout.arranger
        arranger.choose_size("stats", Size.SQUARE)
        self.window.set_unlocked(False)
        saved = self.window.book.setting(NARROW_SETTING, None)
        self.assertIsNotNone(saved, "saved as the narrow layout")
        before = self.window.book.setting(LAYOUT_SETTING, None)
        self.window.resize(1900, 1000)
        self.app.processEvents()
        self.assertEqual(self.window.layout_shown, wide, "the wide layout is as it was")
        self.assertEqual(self.window.book.setting(LAYOUT_SETTING, None), before)
        self.window.resize(1100, 1000)
        self.app.processEvents()
        self.assertIs(present(self.window.layout_shown.get("stats")).size, Size.SQUARE, "kept")
        self.window.resize(1300, 1400)  # upright: half of a big monitor
        self.app.processEvents()
        self.assertEqual(grid.columns, 2)

    def test_small_sizes_show_the_compact_panels(self) -> None:
        self.window.set_unlocked(True)
        board = present(self.window.panels).board
        self.assertTrue(board.tools.isVisibleTo(board), "Square: the tools shown")
        self.window.square_layout.arranger.choose_size("board", Size.SMALL)
        self.app.processEvents()
        self.assertLess(board.columns, 3, "one cell: no room for the tools")
        self.assertFalse(board.tools.isVisibleTo(board))
        self.assertTrue(board.tasks.isVisibleTo(board), "the list always shows")
        self.window.square_layout.arranger.choose_size("notes", Size.SMALL)
        notes = present(self.window.panels).notes
        slot = present(self.window.panels).grid.slots["notes"]
        slot.resize(460, slot.height())  # one column on a laptop (offscreen text is wide)
        self.assertFalse(notes._side.isVisibleTo(notes), "narrow: no saved list")
        slot.resize(700, slot.height())
        self.assertTrue(notes._side.isVisibleTo(notes), "room again: the saved list")

    def test_reset_puts_the_default_back(self) -> None:
        self.window.set_unlocked(True)
        self.window.square_layout.arranger.choose_size("stats", Size.SMALL)
        self.window.title_bar.reset.click()
        self.assertEqual(self.window.layout_shown, DEFAULT)

    def test_switching_theme_or_to_mini_view_locks_and_keeps_the_layout(self) -> None:
        self.window.set_unlocked(True)
        self.window.square_layout.arranger.choose_size("stats", Size.SMALL)
        self.window.set_theme(Background.ABYSS, Highlight.ARCANE)
        self.app.processEvents()
        self.assertFalse(self.window.unlocked)
        self.assertEqual(self.window.layout_shown.get("stats").size, Size.SMALL)
        self.window.set_unlocked(True)
        self.window.open_mini()
        self.assertFalse(self.window.unlocked)
        self.window.close_mini()
        self.assertTrue(self.window.isVisible())


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class PanelFormTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = qt_app()

    def test_under_600_pixels_a_panel_is_narrow(self) -> None:
        self.assertTrue(is_narrow(599))
        self.assertFalse(is_narrow(600))

    def test_a_panel_takes_its_form_from_its_width_and_is_told_only_of_changes(self) -> None:
        class Panel(QWidget):
            def __init__(self) -> None:
                super().__init__()
                self.told: list[tuple[bool, bool]] = []

            def fit_to(self, *, short: bool, narrow: bool) -> None:
                self.told.append((short, narrow))

        panel = Panel()
        slot = PanelSlot(PanelKind.NOTES, "notes", panel, lambda _name: [], DEFAULT_THEME)
        self.addCleanup(slot.deleteLater)
        slot.show()  # a hidden widget gets no resize events
        slot.resize(460, 300)
        slot.set_size(Size.SMALL)
        self.assertEqual(panel.told[-1], (True, True), "one column on a laptop: narrow")
        told = len(panel.told)
        slot.resize(500, 300)
        self.assertEqual(len(panel.told), told, "still narrow: not told again")
        slot.resize(630, 300)  # one column on a wide monitor
        self.assertEqual(panel.told[-1], (True, False))
        slot.set_size(Size.SQUARE)
        self.assertEqual(panel.told[-1], (False, False))


if __name__ == "__main__":
    unittest.main()
