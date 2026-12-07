"""Tests for Brick Breaker's page: the mouse, serving, losing balls and the best score."""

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
    from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from qt_fakes import qt_app
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from arcadekit.core import Phase
from arcadekit.vector import Vec
from checks import present
from sealbox.keys import ScryptCost

from numbergoup.games.brick_court import HEIGHT, PADDLE_TOP, BrickCourt
from numbergoup.games.cabinets import Cabinet
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book

CHEAP = ScryptCost(n=2**10)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class BricksPageTests(unittest.TestCase):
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
        self.window.open_game(Cabinet.BRICKS)
        self.app.processEvents()
        self.page = present(self.window.pages).game
        self.view = self.page.view

    def game(self) -> BrickCourt:
        game = self.view.game
        assert isinstance(game, BrickCourt)
        return game

    def screen(self, x: float, y: float) -> QPoint:
        point = self.view.fit().to_screen(x, y)
        return QPoint(round(point[0]), round(point[1]))

    def hover(self, x: float, y: float) -> None:
        at = QPointF(self.screen(x, y))
        move = QMouseEvent(
            QEvent.Type.MouseMove,
            at,
            at,
            Qt.MouseButton.NoButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        )
        QApplication.sendEvent(self.view, move)

    def status(self) -> str:
        return present(self.window._status).text()

    def test_it_opens_waiting_to_serve(self) -> None:
        self.assertTrue(self.view.hasMouseTracking())
        self.assertIn("to serve", self.view.note())
        self.assertIn("the mouse move the paddle", self.page.controls.text())
        self.assertEqual(self.page.bar.score_caption.text(), "SCORE")
        self.assertEqual(list(self.page.bar.variant_buttons), ["forge", "classic"])
        self.assertTrue(self.page.bar.variant_buttons["forge"].isChecked(), "the forge first")
        self.assertIn("quenches", self.page.controls.text())

    def test_the_forge_is_picked_above_the_field_and_s_quenches(self) -> None:
        from numbergoup.games.forge.game import Forge

        self.page.bar.variant_buttons["forge"].click()
        self.app.processEvents()
        game = self.view.game
        assert isinstance(game, Forge)
        QTest.keyClick(self.view, Qt.Key.Key_Return)
        self.assertFalse(game.serving)
        game.away = game.stats.heat_steps * 3
        QTest.keyClick(self.view, Qt.Key.Key_S)
        self.assertEqual((game.heat, game.quenches), (0, 2))

    def test_the_mouse_moves_the_paddle_and_a_click_serves(self) -> None:
        self.hover(5.0, 20.0)
        self.assertAlmostEqual(self.game().paddle.x, 5.0, places=1)
        QTest.mouseClick(self.view, Qt.MouseButton.LeftButton, pos=self.screen(5.0, 20.0))
        self.assertIs(self.game().phase, Phase.PLAYING)
        self.assertEqual(self.view.note(), "", "the banner goes once it's served")
        start = self.game().ball.position.y
        self.view.tick(0.25)
        self.assertLess(self.game().ball.position.y, start, "the ball went up")

    def test_enter_serves(self) -> None:
        self.view.setFocus()
        QTest.keyClick(self.view, Qt.Key.Key_Return)
        self.assertFalse(self.game().serving)

    def test_a_pause_ignores_the_mouse(self) -> None:
        QTest.keyClick(self.view, Qt.Key.Key_Up)
        self.view.set_paused(True)
        before = self.game().paddle.x
        self.hover(2.0, 20.0)
        self.view.tick(0.5)
        self.assertEqual(self.game().paddle.x, before)

    def test_losing_every_ball_ends_it_with_the_score(self) -> None:
        game = self.game()
        QTest.keyClick(self.view, Qt.Key.Key_Up)
        game.score = 42
        for _ in range(game.balls):
            game.serving = False
            game.ball.position = Vec(1.0, PADDLE_TOP + 1)
            game.ball.velocity = Vec(0, 0.2)
            game.target = 20.0
            for _ in range(10):
                self.view.tick(0.05)
            if not game.over:
                self.assertIn("to serve", self.view.note(), "the next ball waits")
        self.assertTrue(game.over)
        self.assertGreater(game.ball.position.y, HEIGHT)
        self.assertIn("New best: 42", self.status())
        self.window.close_game()
        cards = present(self.window.panels).quests[0].cards
        card = next(card for card in cards if card.cabinet is Cabinet.BRICKS)
        self.assertEqual(card.note.text(), "Best 42  ·  1 played")


if __name__ == "__main__":
    unittest.main()
