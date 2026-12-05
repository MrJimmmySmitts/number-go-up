"""Tests for the Tavern's panel grid and Unlock Mode in the Qt main window, run offscreen."""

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
    from PySide6.QtWidgets import QApplication
    from qt_fakes import qt_app
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.tavern import DEFAULT, LayoutError, PanelKind, Size, parse
from numbergoup.vault import ScryptCost

CHEAP = ScryptCost(n=2**10)
PASSWORD = "correct horse"
K = PanelKind


def _no_room(*_args: object) -> None:
    raise LayoutError("There's no room left for that.")


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class TavernTests(unittest.TestCase):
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

    def slot(self, kind: PanelKind):  # type: ignore[no-untyped-def]
        return present(self.window.panels).grid.slots[kind]

    def test_a_new_profile_shows_the_default_layout(self) -> None:
        self.assertEqual(self.window.layout_shown, DEFAULT)
        for kind in PanelKind:
            self.assertTrue(self.slot(kind).isVisible(), kind)
            self.assertFalse(self.slot(kind).cover.isVisible(), "covers only in Unlock Mode")
        grid = present(self.window.panels).grid
        daily, journal = self.slot(K.DAILY).geometry(), self.slot(K.JOURNAL).geometry()
        self.assertLess(
            daily.right(), journal.left(), "Daily tasks on the left, the journal right"
        )
        stats, taproom = self.slot(K.STATS).geometry(), self.slot(K.TAPROOM).geometry()
        self.assertEqual((stats.top(), stats.left()), (0, 0), "the character, top left")
        routine = self.slot(K.ROUTINE).geometry()
        self.assertEqual(taproom.top(), 0)
        self.assertLess(stats.right(), taproom.left(), "the Taproom beside it")
        self.assertEqual((routine.top(), routine.right()), (0, grid.width() - 1), "Add tasks")
        self.assertEqual(grid.rows, 4)

    def test_every_panel_sits_in_its_cells(self) -> None:
        grid = present(self.window.panels).grid
        for placement in self.window.layout_shown:
            self.assertEqual(grid.area(placement), self.slot(placement.kind).geometry())
            middle = grid.mapToGlobal(grid.area(placement).center())
            self.assertIs(self.window.layout_shown.at(*grid.cell_at(middle)), placement)

    def test_rows_are_a_quarter_of_the_screen_and_the_grid_grows_to_scroll(self) -> None:
        grid = present(self.window.panels).grid
        view = grid.parentWidget().parentWidget()  # viewport, then the scroll area
        self.assertAlmostEqual(grid.height(), view.viewport().height(), delta=4, msg="fills it")
        self.window.set_unlocked(True)
        self.window.tavern_layout.arranger.choose_size(
            K.DAILY, Size.BANNER
        )  # pushes the rest down
        self.app.processEvents()
        self.assertEqual(grid.rows, 5)
        self.assertGreater(grid.height(), view.viewport().height(), "taller: it scrolls")
        self.window.tavern_layout.arranger.choose_size(
            K.DAILY, Size.SQUARE
        )  # the others stay pushed
        self.assertEqual(grid.rows, 5)
        self.drag(K.CHALLENGES, onto_cell=(2, 1))  # back into the gap
        self.assertEqual(grid.rows, 4, "the emptied row goes")
        self.assertAlmostEqual(grid.height(), view.viewport().height(), delta=4)

    def test_unlock_mode_covers_the_panels_and_locking_saves(self) -> None:
        self.window.title_bar.unlock.click()
        self.assertTrue(self.window.unlocked)
        self.assertTrue(all(self.slot(kind).cover.isVisible() for kind in PanelKind))
        self.assertIn("Lock layout", self.window.title_bar.unlock.text())
        self.assertTrue(self.window.title_bar.reset.isVisible())
        self.assertEqual(
            present(self.window.panels).grid.rows, 4, "no spare row until a panel is dragged"
        )

        self.window.tavern_layout.arranger.choose_size(K.STATS, Size.WIDE)
        self.assertEqual(self.window.layout_shown.get(K.STATS).size, Size.WIDE)
        self.assertEqual(self.book_setting(), "", "not saved until locked")
        self.window.title_bar.unlock.click()
        self.assertFalse(self.window.unlocked)
        self.assertFalse(self.slot(K.STATS).cover.isVisible())
        self.assertEqual(present(parse(self.book_setting()).get(K.STATS)).size, Size.WIDE)

        reopened = self.reopen()
        self.assertEqual(reopened.layout_shown.get(K.STATS).size, Size.WIDE, "kept")

    def book_setting(self) -> str:
        return str(self.window.book.setting("tavern.layout", ""))

    def drag(
        self, kind: PanelKind, onto: PanelKind | None = None, onto_cell: tuple[int, int] = (0, 0)
    ) -> None:
        grid, cover = present(self.window.panels).grid, self.slot(kind).cover
        layout = self.window.layout_shown
        start = grid.mapToGlobal(
            grid.cell_rect(layout.get(kind).column, layout.get(kind).row).center()
        )
        if onto is not None:
            onto_cell = (layout.get(onto).column, layout.get(onto).row)
        target = grid.mapToGlobal(grid.cell_rect(*onto_cell).center())
        cover.drag_started.emit(start)
        cover.drag_moved.emit(target)
        cover.drag_ended.emit(target)

    def test_dropping_a_panel_on_another_trades_places_keeping_sizes(self) -> None:
        self.window.set_unlocked(True)
        self.drag(K.DUTIES, onto=K.JOURNAL)  # both 2x1
        layout = self.window.layout_shown
        self.assertEqual((layout.get(K.DUTIES).column, layout.get(K.DUTIES).row), (2, 1))
        self.assertEqual((layout.get(K.JOURNAL).column, layout.get(K.JOURNAL).row), (0, 3))

    def test_a_bigger_panel_traded_in_pushes_others_down(self) -> None:
        self.window.set_unlocked(True)
        self.drag(K.JOURNAL, onto=K.DAILY)  # 2x1 onto 2x2
        layout = self.window.layout_shown
        self.assertEqual(layout.get(K.DAILY).size, Size.SQUARE, "keeps its size")
        self.assertEqual((layout.get(K.DAILY).column, layout.get(K.DAILY).row), (2, 1))
        self.assertGreater(layout.rows, 4, "something was pushed below the screen")
        for placement in layout:  # and every panel is drawn where it is
            self.assertEqual(
                present(self.window.panels).grid.area(placement),
                self.slot(placement.kind).geometry(),
            )

    def test_the_drop_outline_shows_where_it_lands(self) -> None:
        self.window.set_unlocked(True)
        grid, cover = present(self.window.panels).grid, self.slot(K.NOTES).cover
        notes = self.window.layout_shown.get(K.NOTES)
        cover.drag_started.emit(grid.mapToGlobal(grid.area(notes).center()))
        self.assertEqual(grid.rows, 5, "a spare row to drop into")
        cover.drag_moved.emit(grid.mapToGlobal(grid.cell_rect(0, 4).center()))
        self.assertTrue(grid._mark.isVisible() and grid._mark.fits)
        self.assertEqual(grid._mark.geometry(), grid.cell_rect(0, 4, 2, 1))
        cover.drag_ended.emit(grid.mapToGlobal(grid.cell_rect(0, 4).center()))
        self.assertEqual(self.window.layout_shown.get(K.NOTES).row, 4)
        self.assertEqual(grid.rows, 5, "its row stays; the spare one goes")

    def test_dragging_the_corner_snaps_to_a_size(self) -> None:
        self.window.set_unlocked(True)
        grid, grip = present(self.window.panels).grid, self.slot(K.STATS).cover.grip
        self.assertTrue(grip.isVisible())
        grip.started.emit()
        grip.moved.emit(grid.mapToGlobal(grid.cell_rect(1, 0).center()))
        grip.ended.emit(grid.mapToGlobal(grid.cell_rect(1, 0).center()))
        self.assertEqual(self.window.layout_shown.get(K.STATS).size, Size.WIDE)
        grip.started.emit()
        grip.ended.emit(grid.mapToGlobal(grid.cell_rect(0, 0).center()))
        self.assertEqual(self.window.layout_shown.get(K.STATS).size, Size.SMALL)
        grip.started.emit()
        grip.ended.emit(grid.mapToGlobal(grid.cell_rect(0, 1).center()))
        self.assertEqual(self.window.layout_shown.get(K.STATS).size, Size.LONG)
        self.assertEqual(grid.rows, self.window.layout_shown.rows, "no spare row once let go")

    def test_a_real_mouse_drag_moves_a_panel_and_a_click_doesnt(self) -> None:
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtTest import QTest

        self.window.set_unlocked(True)
        grid, cover = present(self.window.panels).grid, self.slot(K.NOTES).cover
        before = self.window.layout_shown.get(K.NOTES)
        QTest.mouseClick(cover, Qt.MouseButton.LeftButton, pos=QPoint(20, 20))
        QTest.mouseClick(cover, Qt.MouseButton.RightButton, pos=QPoint(20, 20))
        self.assertEqual(self.window.layout_shown.get(K.NOTES), before, "a click isn't a drag")
        drop = cover.mapFromGlobal(grid.mapToGlobal(grid.cell_rect(0, 4).center()))
        QTest.mousePress(cover, Qt.MouseButton.LeftButton, pos=QPoint(20, 20))
        QTest.mouseMove(cover, QPoint(22, 21))  # under the threshold: not yet a drag
        self.assertEqual(grid.rows, 4)
        QTest.mouseMove(cover, drop)
        self.assertEqual(grid.rows, 5, "dragging: a spare row to drop into")
        QTest.mouseRelease(cover, Qt.MouseButton.LeftButton, pos=drop)
        self.assertEqual(self.window.layout_shown.get(K.NOTES).row, 4)

    def test_a_real_mouse_drag_on_the_corner_resizes(self) -> None:
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtTest import QTest

        self.window.set_unlocked(True)
        grid, grip = present(self.window.panels).grid, self.slot(K.STATS).cover.grip
        target = grip.mapFromGlobal(grid.mapToGlobal(grid.cell_rect(1, 0).center()))
        QTest.mouseMove(grip, target)  # not pressed: nothing happens
        QTest.mousePress(grip, Qt.MouseButton.LeftButton, pos=QPoint(4, 4))
        QTest.mouseMove(grip, target)
        QTest.mouseRelease(grip, Qt.MouseButton.LeftButton, pos=target)
        QTest.mouseRelease(grip, Qt.MouseButton.LeftButton, pos=target)  # a stray release
        self.assertEqual(self.window.layout_shown.get(K.STATS).size, Size.WIDE)

    def test_places_that_dont_fit_are_outlined_and_refused(self) -> None:
        self.window.set_unlocked(True)
        grid, cover = present(self.window.panels).grid, self.slot(K.DAILY).cover
        daily = self.window.layout_shown
        start = grid.mapToGlobal(grid.area(daily.get(K.DAILY)).center())
        far_right = grid.mapToGlobal(grid.cell_rect(3, 1).center())
        cover.drag_moved.emit(far_right)  # not dragging yet: ignored
        cover.drag_started.emit(start)
        with mock.patch("numbergoup.ui_qt.tavern.arranger.move", side_effect=_no_room):
            cover.drag_moved.emit(far_right)
            self.assertTrue(grid._mark.isVisible())
            self.assertFalse(grid._mark.fits)
            with mock.patch("numbergoup.ui_qt.main_window.layout.QApplication.beep"):
                cover.drag_ended.emit(far_right)
        self.assertIn("no room", self.window._status.text())
        self.assertEqual(self.window.layout_shown, daily)
        grip = self.slot(K.STATS).cover.grip
        grip.started.emit()
        with mock.patch("numbergoup.ui_qt.tavern.arranger.resize", side_effect=_no_room):
            grip.moved.emit(grid.mapToGlobal(grid.cell_rect(3, 3).center()))
            self.assertFalse(grid._mark.fits)

    def test_no_room_left_is_refused_with_a_reason(self) -> None:
        self.window.set_unlocked(True)
        with (
            mock.patch("numbergoup.tavern.MAX_ROWS", 4),  # a grid that can't grow
            mock.patch("numbergoup.ui_qt.main_window.layout.QApplication.beep"),
        ):
            self.window.tavern_layout.arranger.choose_size(K.NOTES, Size.BANNER)
        self.assertIn("no room left", self.window._status.text())
        self.assertEqual(self.window.layout_shown.get(K.NOTES).size, Size.WIDE)

    def test_the_size_picker_names_each_size_with_a_picture(self) -> None:
        self.window.set_unlocked(True)
        cover = self.slot(K.DUTIES).cover
        self.assertIn("Wide · 2×1", cover.size_button.text())
        cover.size_menu.aboutToShow.emit()
        actions = cover.size_menu.actions()
        self.assertEqual(
            [a.text() for a in actions],
            ["Small · 1×1", "Wide · 2×1", "Long · 1×2", "Banner · 4×1", "Square · 2×2"],
        )
        self.assertTrue(all(a.isEnabled() and not a.icon().isNull() for a in actions))
        self.assertEqual([a.isChecked() for a in actions], [False, True, False, False, False])

    def test_small_sizes_show_the_compact_panels(self) -> None:
        self.window.set_unlocked(True)
        daily = present(self.window.panels).boards[0]
        self.assertTrue(daily._filters.isVisibleTo(daily), "Square: search shown")
        self.window.tavern_layout.arranger.choose_size(K.DAILY, Size.WIDE)
        self.assertFalse(daily._filters.isVisibleTo(daily), "one row: no search")
        self.window.tavern_layout.arranger.choose_size(K.STATS, Size.SMALL)
        strip = present(self.window.panels).strip
        self.assertFalse(strip._skill_box.isVisibleTo(strip), "one column: no skills")
        self.window.tavern_layout.arranger.choose_size(K.STATS, Size.BANNER)
        self.assertTrue(strip._skill_box.isVisibleTo(strip))
        self.window.tavern_layout.arranger.choose_size(K.NOTES, Size.SMALL)
        notes = present(self.window.panels).notes
        self.assertFalse(notes._side.isVisibleTo(notes), "one column: no saved list")

    def test_reset_puts_the_default_back(self) -> None:
        self.window.set_unlocked(True)
        self.window.tavern_layout.arranger.choose_size(K.STATS, Size.WIDE)
        self.window.title_bar.reset.click()
        self.assertEqual(self.window.layout_shown, DEFAULT)

    def test_switching_theme_or_to_mini_view_locks_and_keeps_the_layout(self) -> None:
        self.window.set_unlocked(True)
        self.window.tavern_layout.arranger.choose_size(K.STATS, Size.WIDE)
        self.window.toggle_theme()
        self.app.processEvents()
        self.assertFalse(self.window.unlocked)
        self.assertEqual(self.window.layout_shown.get(K.STATS).size, Size.WIDE)
        self.window.set_unlocked(True)
        self.window.open_mini()
        self.assertFalse(self.window.unlocked)
        self.window.close_mini()
        self.assertTrue(self.window.isVisible())


if __name__ == "__main__":
    unittest.main()
