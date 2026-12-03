"""Tests for the Tavern's panel grid and Unlock Mode in the Qt main window, run offscreen."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtWidgets import QApplication
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.tavern import DEFAULT, PanelKind, Size, move, parse
from numbergoup.vault import ScryptCost

CHEAP = ScryptCost(n=2**10)
PASSWORD = "correct horse"
K = PanelKind


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class TavernTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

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
        return self.window.grid.slots[kind]

    def test_a_new_profile_shows_the_default_layout(self) -> None:
        self.assertEqual(self.window.layout_shown, DEFAULT)
        for kind in PanelKind:
            self.assertTrue(self.slot(kind).isVisible(), kind)
            self.assertFalse(self.slot(kind).cover.isVisible(), "covers only in Unlock Mode")
        grid = self.window.grid
        daily, journal = self.slot(K.DAILY).geometry(), self.slot(K.JOURNAL).geometry()
        self.assertLess(daily.right(), journal.left(), "Daily tasks on the left, the journal right")
        self.assertEqual(grid.area(DEFAULT.get(K.STATS)).width(), grid.width(), "a banner")

    def test_unlock_mode_covers_the_panels_and_locking_saves(self) -> None:
        self.window.title_bar.unlock.click()
        self.assertTrue(self.window.unlocked)
        self.assertTrue(all(self.slot(kind).cover.isVisible() for kind in PanelKind))
        self.assertIn("Lock layout", self.window.title_bar.unlock.text())
        self.assertTrue(self.window.title_bar.reset.isVisible())

        self.window._arranger.choose_size(K.STATS, Size.HALF_BANNER)
        self.assertEqual(self.window.layout_shown.get(K.STATS).size, Size.HALF_BANNER)
        self.assertEqual(self.book_setting(), "", "not saved until locked")
        self.window.title_bar.unlock.click()
        self.assertFalse(self.window.unlocked)
        self.assertFalse(self.slot(K.STATS).cover.isVisible())
        self.assertEqual(parse(self.book_setting()).get(K.STATS).size, Size.HALF_BANNER)

        reopened = self.reopen()
        self.assertEqual(reopened.layout_shown.get(K.STATS).size, Size.HALF_BANNER, "kept")

    def book_setting(self) -> str:
        return str(self.window.book.setting("tavern.layout", ""))

    def test_dragging_a_panel_onto_another_swaps_them(self) -> None:
        self.window.set_unlocked(True)
        grid, cover = self.window.grid, self.slot(K.DAILY).cover
        start = grid.mapToGlobal(grid.area(DEFAULT.get(K.DAILY)).center())
        target = grid.mapToGlobal(grid.area(DEFAULT.get(K.NOTES)).center())
        cover.drag_started.emit(start)
        cover.drag_moved.emit(target)
        cover.drag_ended.emit(target)
        layout = self.window.layout_shown
        self.assertEqual((layout.get(K.DAILY).column, layout.get(K.DAILY).row), (2, 4))
        self.assertEqual((layout.get(K.NOTES).column, layout.get(K.NOTES).row), (0, 1))

    def test_the_drop_outline_matches_the_panels_after_a_swap(self) -> None:
        self.window.set_unlocked(True)
        self.window._arranger._try(move(DEFAULT, K.DAILY, 2, 4))  # Daily and Notes swap
        self.app.processEvents()
        grid = self.window.grid
        for placement in self.window.layout_shown:
            self.assertEqual(
                grid.area(placement), self.slot(placement.kind).geometry(), placement.kind
            )
            middle = grid.mapToGlobal(grid.area(placement).center())
            column, row = grid.cell_at(middle)
            self.assertIs(self.window.layout_shown.at(column, row), placement, placement.kind)

        # Notes now sits where Daily was; drag it back onto Daily.
        cover = self.slot(K.NOTES).cover
        start = grid.mapToGlobal(grid.area(self.window.layout_shown.get(K.NOTES)).center())
        target = grid.mapToGlobal(grid.area(self.window.layout_shown.get(K.DAILY)).center())
        cover.drag_started.emit(start)
        cover.drag_moved.emit(target)
        self.assertTrue(grid._mark.isVisible() and grid._mark.fits)
        self.assertEqual(grid._mark.geometry(), self.slot(K.DAILY).geometry())
        cover.drag_ended.emit(target)
        self.assertEqual(self.window.layout_shown, DEFAULT)

    def test_dragging_the_corner_snaps_to_an_allowed_size(self) -> None:
        self.window.set_unlocked(True)
        grid, grip = self.window.grid, self.slot(K.STATS).cover.grip
        self.assertTrue(grip.isVisible())
        half = grid.area(DEFAULT.get(K.DAILY))  # columns 0 and 1
        grip.started.emit()
        grip.moved.emit(grid.mapToGlobal(half.topRight()))
        grip.ended.emit(grid.mapToGlobal(half.topRight()))
        self.assertEqual(self.window.layout_shown.get(K.STATS).size, Size.HALF_BANNER)

        grip.started.emit()
        far = grid.mapToGlobal(grid.rect().bottomRight())  # 4 x 6: Banner is nearest
        grip.ended.emit(far)
        self.assertEqual(self.window.layout_shown.get(K.STATS).size, Size.BANNER)

    def test_a_corner_dragged_where_there_is_no_room_is_refused(self) -> None:
        self.window.set_unlocked(True)
        grid, grip = self.window.grid, self.slot(K.DAILY).cover.grip
        grip.started.emit()
        with mock.patch("numbergoup.ui_qt.app.QApplication.beep"):
            grip.ended.emit(grid.mapToGlobal(grid.rect().bottomRight()))
        self.assertIn("no room", self.window._status.text())
        self.assertEqual(self.window.layout_shown, DEFAULT)

    def test_no_room_is_refused_with_a_reason(self) -> None:
        self.window.set_unlocked(True)
        with mock.patch("numbergoup.ui_qt.app.QApplication.beep"):
            self.window._arranger.choose_size(K.DAILY, Size.FULL)
        self.assertIn("no room", self.window._status.text())
        self.assertEqual(self.window.layout_shown, DEFAULT)

    def test_the_size_picker_offers_only_sizes_with_room(self) -> None:
        self.window.set_unlocked(True)
        cover = self.slot(K.DUTIES).cover
        cover.size_menu.aboutToShow.emit()
        enabled = {a.text().split("  ")[0] for a in cover.size_menu.actions() if a.isEnabled()}
        self.assertEqual(enabled, {"Half banner"})
        self.assertEqual(len(cover.size_menu.actions()), len(K.DUTIES.sizes))

    def test_reset_puts_the_default_back(self) -> None:
        self.window.set_unlocked(True)
        self.window._arranger.choose_size(K.STATS, Size.HALF_BANNER)
        self.window.title_bar.reset.click()
        self.assertEqual(self.window.layout_shown, DEFAULT)

    def test_switching_theme_or_to_mini_view_locks_and_keeps_the_layout(self) -> None:
        self.window.set_unlocked(True)
        self.window._arranger.choose_size(K.STATS, Size.HALF_BANNER)
        self.window.toggle_theme()
        self.app.processEvents()
        self.assertFalse(self.window.unlocked)
        self.assertEqual(self.window.layout_shown.get(K.STATS).size, Size.HALF_BANNER)
        self.window.set_unlocked(True)
        self.window.open_mini()
        self.assertFalse(self.window.unlocked)
        self.window.close_mini()
        self.assertTrue(self.window.isMaximized() or self.window.isVisible())


if __name__ == "__main__":
    unittest.main()
