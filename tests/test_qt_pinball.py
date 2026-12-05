"""Tests for Pinball's page: the plunger and flipper keys, nudging and the best score."""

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

from numbergoup.games.arcade.core import Phase
from numbergoup.games.arcade.vector import Vec
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.pinball import BALLS, Pinball
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.vault import ScryptCost

CHEAP = ScryptCost(n=2**10)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class PinballPageTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def setUp(self) -> None:
        from numbergoup.ui_qt.app import MainWindow

        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        store = ProfileStore(Path(self._dir.name), cost=CHEAP)
        database, _ = store.create("Jim", "correct horse")
        self.book = Book(database)
        self.window = MainWindow(self.book)
        self.window.resize(1600, 1000)
        self.window.show()
        self.addCleanup(lambda: self.window.close() if self.window.isVisible() else None)
        self.app.processEvents()
        self.window.open_game(Cabinet.PINBALL)
        self.app.processEvents()
        self.page = present(self.window.pages).game
        self.view = self.page.view

    def game(self) -> Pinball:
        game = self.view.game
        assert isinstance(game, Pinball)
        return game

    def test_it_opens_waiting_on_the_plunger(self) -> None:
        self.assertIn("pull the plunger", self.view.note())
        self.assertIn("nudges", self.page.controls.text())
        self.assertFalse(self.view.hasMouseTracking(), "no mouse needed")

    def test_the_plunger_keys_launch_the_ball(self) -> None:
        QTest.keyPress(self.view, Qt.Key.Key_Down)
        self.assertIs(self.game().phase, Phase.PLAYING)
        for _ in range(2):
            self.view.tick(0.25)  # (a frame makes at most a quarter-second of steps)
        self.assertGreater(self.game().pull, 0.4)
        self.assertEqual(self.view.note(), "", "no note while it's pulled")
        QTest.keyRelease(self.view, Qt.Key.Key_Down)
        self.assertFalse(self.game().serving)
        self.view.tick(0.2)
        self.assertLess(self.game().ball.position.y, 30, "up the lane")

    def test_the_flipper_keys(self) -> None:
        for key, left in ((Qt.Key.Key_Z, True), (Qt.Key.Key_Slash, False)):
            QTest.keyPress(self.view, key)
            bar = self.game().left if left else self.game().right
            self.assertTrue(bar.held)
            self.view.tick(0.1)
            self.assertTrue(bar.raised)
            QTest.keyRelease(self.view, key)
            self.assertFalse(bar.held)

    def test_nudging_too_much_tilts(self) -> None:
        game = self.game()
        game.start()
        game.serving = False
        game.ball.position = Vec(9, 18)
        for _ in range(3):
            QTest.keyClick(self.view, Qt.Key.Key_Up)
        self.assertTrue(game.tilted)
        self.assertFalse(self.view.grab().isNull(), "TILT draws")

    def test_draining_every_ball_ends_it_with_the_score(self) -> None:
        game = self.game()
        game.start()
        game.score = 1234
        for _ in range(BALLS):
            game.serving = False
            game.ball.position = Vec(9.25, 33.0)
            game.ball.velocity = Vec(0, 0.1)
            for _ in range(10):
                self.view.tick(0.05)
        self.assertTrue(game.over)
        self.assertIn("New best: 1,234", present(self.window._status).text())
        self.window.close_game()
        cards = present(self.window.pages).taproom.cards
        card = next(card for card in cards if card.cabinet is Cabinet.PINBALL)
        self.assertEqual(card.note.text(), "Best 1,234  ·  1 played")


if __name__ == "__main__":
    unittest.main()
