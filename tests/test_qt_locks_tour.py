"""Magical Locks' tour of its modes in the main window, and Settings' hidden way to it."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from qt_fakes import qt_app
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from checks import present
from magicallocks.guided import GuidedLock
from sealbox.keys import ScryptCost

from numbergoup.games.cabinets import Cabinet
from numbergoup.profiles import ProfileStore
from numbergoup.service.arcade import variant_setting
from numbergoup.service.book import Book


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class LocksTourTests(unittest.TestCase):
    def setUp(self) -> None:
        from numbergoup.ui_qt.app import MainWindow

        self.app = qt_app()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        store = ProfileStore(Path(folder.name), cost=ScryptCost(n=2**10))
        database, _ = store.create("Jim", "correct horse")
        self.book = Book(database)
        self.window = MainWindow(self.book)
        self.window.resize(1440, 900)
        self.window.show()
        self.addCleanup(lambda: self.window.close() if self.window.isVisible() else None)
        self.settle()
        self.page = present(self.window.pages).game

    def settle(self) -> None:
        for _ in range(3):
            self.app.processEvents()

    def play(self, cabinet: Cabinet = Cabinet.MINES) -> None:
        self.window.open_game(cabinet)
        self.settle()

    def test_the_first_play_is_toured_then_goes_on_to_the_tutorial(self) -> None:
        self.play()
        tour = present(self.page.locks_tour.tour)
        self.assertEqual(tour.card.step.text(), "1 of 5")
        for _stop in range(tour.count):
            tour.next()
            self.settle()
        self.assertIsInstance(self.page.view.game, GuidedLock)
        self.assertEqual(self.book.arcade.scores().plays(Cabinet.MINES), 0, "samples don't count")
        self.page.locks_tour.tour = None
        self.play()
        self.assertIsNone(self.page.locks_tour.tour, "only once")

    def test_another_game_has_no_tour(self) -> None:
        self.play(Cabinet.SNAKE)
        self.assertIsNone(self.page.locks_tour.tour)

    def test_t_in_settings_shows_the_way_to_it_again(self) -> None:
        self.book.set_setting(variant_setting(Cabinet.MINES), "trinket.standard")
        hidden = present(self.window.title_bar).settings.locks_tour
        menu = hidden.parent()
        menu.popup(self.window.pos())
        self.assertFalse(hidden.action.isVisible())
        QTest.keyClick(menu, Qt.Key.Key_T)
        self.assertTrue(hidden.action.isVisible())
        menu.close()
        hidden.action.trigger()
        self.settle()
        present(self.page.locks_tour.tour).card.skip.click()
        self.settle()
        self.assertEqual(self.page.view.variant, "trinket.standard", "what was picked is back")
        menu.popup(self.window.pos())
        self.assertFalse(hidden.action.isVisible(), "hidden again")
        menu.close()


if __name__ == "__main__":
    unittest.main()
