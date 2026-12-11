"""Tests for a game's page in the app (arcadeshell's, kept in the book), run offscreen."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from typing import TYPE_CHECKING
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from qt_fakes import qt_app
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from checks import present, unlock

if TYPE_CHECKING:
    from numbergoup.ui_qt.quests.card import QuestCard

from arcadekit.collide import Ball, Post, Solid, Wall, move
from arcadekit.core import STEP, ArcadeGame, Control, Phase
from arcadekit.vector import Vec
from sealbox.keys import ScryptCost

from numbergoup.games.cabinets import Cabinet
from numbergoup.palette import Background, Highlight
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book

CHEAP = ScryptCost(n=2**10)


class Bounce(ArcadeGame):
    """A test game: a ball bounces round a box; steer a bat; it's over when the ball sinks."""

    width = 160.0
    height = 100.0

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        self.bat = 80.0
        self.ball = Ball(Vec(80, 50), Vec(self.random.uniform(-1, 1), -1.2), 3)
        self.clicked: list[tuple[float, float, bool]] = []

    def pressed(self, control: Control) -> None:
        self.start()

    def pointed(self, x: float, y: float, *, alt: bool) -> None:
        self.clicked.append((x, y, alt))
        self.start()

    def update(self) -> None:
        self.bat += 2 * (self.held(Control.RIGHT) - self.held(Control.LEFT))
        solids: list[Solid] = [
            Wall(Vec(0, 0), Vec(160, 0)),
            Wall(Vec(0, 0), Vec(0, 100)),
            Wall(Vec(160, 0), Vec(160, 100)),
            Post(Vec(80, 20), 6, tag="bumper"),
        ]
        for hit in move(self.ball, solids):
            self.score += 10 if hit.solid.tag == "bumper" else 1
        if self.ball.position.y > self.height:
            self.end()


def draw(sketch: object, game: Bounce) -> None:
    from sketchkit.qt.sketch import QtSketch

    assert isinstance(sketch, QtSketch)
    colours = sketch.colours
    sketch.frame(0, 0, game.width, game.height)
    sketch.placeholder(10, 10, 30, 20, "bat")
    sketch.circle(Vec(80, 20), 6, line=colours.amber)
    sketch.circle(game.ball.position, game.ball.radius, fill=colours.primary)
    sketch.box(game.bat - 10, 92, 20, 3, fill=colours.text, radius=1)
    sketch.line(Vec(0, 99), Vec(160, 99), colour=colours.red)
    sketch.text(80, 60, "test", points=8, bold=True)


def shelf_of() -> dict[Cabinet, object]:
    from numbergoup import shelf

    return shelf.SHELF  # type: ignore[return-value]


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class ArcadeTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def setUp(self) -> None:
        from arcadeshell.spec import GameSpec

        from numbergoup import shelf
        from numbergoup.ui_qt.app import MainWindow

        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        store = ProfileStore(Path(self._dir.name), cost=CHEAP)
        database, _ = store.create("Jim", "correct horse")
        self.spec = GameSpec(
            Cabinet.SNAKE.key,
            Cabinet.SNAKE.label,
            lambda seed, _variant, _player: Bounce(seed),
            draw,
            controls="Left and right steer",
            ready="Press a key to start",
        )
        patch = mock.patch.dict(shelf.SHELF, {Cabinet.SNAKE: self.spec})
        patch.start()
        self.addCleanup(patch.stop)
        self.book = Book(database)
        self.addCleanup(unlock(self.book))
        self.window = MainWindow(self.book)
        self.window.resize(1600, 1000)
        self.window.show()
        self.addCleanup(lambda: self.window.close() if self.window.isVisible() else None)
        self.app.processEvents()

    def snake_card(self) -> QuestCard:
        cards = present(self.window.panels).side_quests.cards
        return next(card for card in cards if card.cabinet is Cabinet.SNAKE)

    def open(self) -> None:
        card = self.snake_card()
        self.assertTrue(card.ready)
        self.assertEqual(card.note.text(), "Not played yet")
        QTest.mouseClick(card, Qt.MouseButton.LeftButton)
        self.app.processEvents()
        self.page = present(self.window.pages).game
        self.view = self.page.view

    def game(self) -> Bounce:
        game = self.view.game
        assert isinstance(game, Bounce)
        return game

    def run_for(self, seconds: float) -> None:
        self.view.tick(seconds)

    def test_a_game_opens_from_its_card_and_waits_for_the_first_move(self) -> None:
        self.open()
        self.assertTrue(self.window.game_open)
        self.assertIn("Expeditions", self.page.title.text())
        self.assertIn("Left and right steer", self.page.controls.text())
        self.assertEqual(self.view.note(), "Press a key to start")
        self.run_for(1.0)
        self.assertEqual(self.game().ticks, 0, "nothing moves before the first move")
        self.assertIs(self.window.focusWidget(), self.view, "keys go to the game")

    def test_keys_steer_and_time_moves_in_steps(self) -> None:
        self.open()
        QTest.keyPress(self.view, Qt.Key.Key_Right)
        self.assertIs(self.game().phase, Phase.PLAYING)
        self.assertTrue(self.game().held(Control.RIGHT))
        self.run_for(STEP * 10)
        self.assertEqual(self.game().ticks, 10)
        self.assertEqual(self.game().bat, 100)
        QTest.keyRelease(self.view, Qt.Key.Key_Right)
        self.assertFalse(self.game().held(Control.RIGHT))
        QTest.keyPress(self.view, Qt.Key.Key_D)  # the letters work too
        self.assertTrue(self.game().held(Control.RIGHT))
        self.assertEqual(self.view.note(), "")

    def test_pausing_with_p_and_when_looking_away(self) -> None:
        self.open()
        QTest.keyPress(self.view, Qt.Key.Key_Space)
        self.assertFalse(self.view.paused, "nothing to pause before it starts")
        self.assertIs(self.game().phase, Phase.READY, "and Space doesn't start it")
        QTest.keyPress(self.view, Qt.Key.Key_Left)
        QTest.keyPress(self.view, Qt.Key.Key_Space)
        self.assertTrue(self.view.paused)
        self.assertFalse(self.game().held(Control.LEFT), "keys are let go")
        self.assertIn("Paused", self.view.note())
        self.assertEqual(self.page.bar.pause.text(), "Carry on")
        ticks = self.game().ticks
        self.run_for(1.0)
        self.assertEqual(self.game().ticks, ticks, "time stands still")
        QTest.mouseClick(self.view, Qt.MouseButton.LeftButton)
        self.assertFalse(self.view.paused, "a click carries on")
        self.assertEqual(self.game().clicked, [], "without clicking in the game")
        self.page.bar.pause.click()
        self.assertTrue(self.view.paused)
        self.page.bar.pause.click()
        self.assertFalse(self.view.paused)
        self.window.close_game()
        self.assertTrue(self.view.paused, "leaving pauses it")
        self.assertTrue(present(self.window.panels).grid.isVisible(), "back to the panels")

    def test_clicks_reach_the_game_in_its_units(self) -> None:
        self.open()
        fit = self.view.fit()
        point = fit.to_screen(40, 25)
        QTest.mouseClick(
            self.view, Qt.MouseButton.RightButton, pos=QPoint(round(point[0]), round(point[1]))
        )
        ((x, y, alt),) = self.game().clicked
        self.assertAlmostEqual(x, 40, delta=0.5)
        self.assertAlmostEqual(y, 25, delta=0.5)
        self.assertTrue(alt)
        QTest.mouseClick(self.view, Qt.MouseButton.LeftButton, pos=QPoint(2, 2))
        self.assertEqual(len(self.game().clicked), 1, "outside the play area")

    def test_a_finished_game_is_noted_and_a_new_best_announced(self) -> None:
        self.open()
        QTest.keyPress(self.view, Qt.Key.Key_Return)  # the action key starts it
        self.assertTrue(self.game().held(Control.ACTION))
        while not self.game().over:
            self.run_for(0.2)
        score = self.game().score
        self.assertGreater(score, 0)
        self.assertEqual(self.view.note(), "Game over · Enter for a new game")
        self.assertEqual(self.book.arcade.best(Cabinet.SNAKE), score)
        self.assertIn("New best", present(self.window._status).text())
        self.assertEqual(self.page.bar.best.text(), f"{score:,}")
        self.run_for(0.2)
        self.assertEqual(self.book.arcade.scores().plays(Cabinet.SNAKE), 1, "noted once")

        QTest.keyPress(self.view, Qt.Key.Key_Return)
        self.assertFalse(self.game().over, "a new game")
        self.assertEqual(self.page.bar.score.text(), "0")
        self.page.bar.again.click()
        self.assertIs(self.game().phase, Phase.READY)
        QTest.keyPress(self.page, Qt.Key.Key_Escape)
        self.assertTrue(present(self.window.panels).grid.isVisible(), "back to the panels")
        card = self.snake_card()
        self.assertEqual(card.note.text(), f"Best {score:,}  ·  1 played")

    def test_it_draws_in_both_themes(self) -> None:
        self.open()
        QTest.keyPress(self.view, Qt.Key.Key_Return)
        self.run_for(0.5)
        self.assertFalse(self.view.grab().isNull())
        self.window.set_theme(Background.ABYSS, Highlight.ARCANE)
        self.app.processEvents()
        self.assertFalse(self.window.game_open, "a new theme rebuilds the window")
        self.window.open_game(Cabinet.SNAKE)
        self.assertTrue(present(self.window.pages).game.isVisible())

    def test_the_open_world_takes_the_party_from_the_level(self) -> None:
        from expeditions.wild.expedition import Expedition

        from numbergoup.service.arcade import variant_setting
        from numbergoup.shelf import snake
        from numbergoup.shelf.snake import EXPLORE

        self.book.set_setting(variant_setting(Cabinet.SNAKE), EXPLORE)
        level = mock.patch.object(self.book.arcade, "level", return_value=4)
        with mock.patch.dict(shelf_of(), {Cabinet.SNAKE: snake.SPEC}), level as asked:
            self.open()
            game = self.view.game
            assert isinstance(game, Expedition)
            self.assertEqual(game.stats.level, 4)
            asked.return_value = 5
            self.page.new_game()
            again = self.view.game
            assert isinstance(again, Expedition)
            self.assertEqual(again.stats.level, 5, "read again for each new game")
        asked.assert_called_with()

    def test_a_box_for_each_prize_the_game_earns(self) -> None:
        from dataclasses import replace

        from numbergoup import shelf

        boxed = replace(self.spec, prizes=lambda game: game.score)
        with mock.patch.dict(shelf.SHELF, {Cabinet.SNAKE: boxed}):
            self.open()
            self.assertTrue(self.page.prizes.isVisibleTo(self.page), "Snake has prizes")
            self.assertEqual(self.page.prizes.text(), "Prizes")
            self.game().score = 2
            self.view.changed.emit()
            self.view.changed.emit()
            self.assertEqual(self.book.prizes.collection().boxes_for(Cabinet.SNAKE), 2)
            self.assertEqual(self.page.prizes.text(), "Prizes (2)")
            self.page.new_game()
            self.game().score = 1
            self.view.changed.emit()
            self.assertEqual(self.book.prizes.collection().boxes_for(Cabinet.SNAKE), 3)
            self.view.stop()

    def test_the_prizes_window_opens_wears_and_buys(self) -> None:
        from numbergoup.games.prizes.catalogue import BY_KEY
        from numbergoup.ui_qt.arcade.prizes import PrizesDialog

        moss, sand = BY_KEY["snake.moss"], BY_KEY["snake.sand"]
        self.open()
        self.view.stop()
        dialog = PrizesDialog(self.page.app, Cabinet.SNAKE)
        self.addCleanup(dialog.deleteLater)
        self.assertFalse(dialog.open_button.isEnabled(), "no box yet")
        for _ in range(6):
            self.book.prizes.earn_box(Cabinet.SNAKE)
        dialog.refresh()
        with mock.patch("numbergoup.service.prizes.pick", return_value=moss):
            dialog.open_button.click()
            self.assertIn("You got Moss", dialog.held.text())
            for _ in range(5):
                dialog.open_button.click()
        self.assertIn("+1 shard", dialog.held.text())
        self.assertFalse(dialog.open_button.isEnabled(), "all opened")
        self.assertEqual(dialog.buttons[sand.key].text(), "Buy · 5 shards")
        dialog.buttons[sand.key].click()
        self.assertEqual(dialog.buttons[sand.key].text(), "Wear")
        dialog.buttons[sand.key].click()
        self.assertEqual(self.book.prizes.collection().worn_in(Cabinet.SNAKE), {sand.slot: sand})
        self.assertEqual(dialog.buttons[sand.key].text(), "Take off")
        dialog.buttons[sand.key].click()
        self.assertEqual(self.book.prizes.collection().worn_in(Cabinet.SNAKE), {})
        self.assertFalse(dialog.buttons["snake.gold"].isEnabled(), "too dear")

    def test_snake_is_on_the_shelf_and_plays(self) -> None:
        from expeditions.classic import Snake

        from numbergoup.games.arcade.variants import CLASSIC
        from numbergoup.service.arcade import variant_setting
        from numbergoup.shelf import snake

        self.book.set_setting(variant_setting(Cabinet.SNAKE), CLASSIC)
        with mock.patch.dict(shelf_of(), {Cabinet.SNAKE: snake.SPEC}):
            self.open()
        game = self.view.game
        assert isinstance(game, Snake)
        self.assertEqual(self.view.note(), "Press an arrow key to set off")
        QTest.keyPress(self.view, Qt.Key.Key_Up)
        QTest.keyRelease(self.view, Qt.Key.Key_Up)
        for _ in range(60):  # a second of frames
            self.run_for(1 / 60)
        self.assertEqual(game.head, (12, 0), "eight cells a second")
        self.assertFalse(self.view.grab().isNull())
        for _ in range(30):
            self.run_for(1 / 60)
        self.assertTrue(game.over, "into the wall")
        # (The seed is random, so now and then the snake eats on its way up: a first best.)
        said = "Game over" if game.score == 0 else f"New best: {game.score}!"
        self.assertIn(said, present(self.window._status).text())
        self.assertFalse(self.view.grab().isNull(), "the crash draws too")


if __name__ == "__main__":
    unittest.main()
