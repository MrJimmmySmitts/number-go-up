"""Tests for the phone games: swipes, the play clock, the game screen and the Tavern's games.

The page is a stand-in (see ``phone_fakes``); nothing here needs a phone.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import UTC, date, datetime
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import flet as ft
    from phone_fakes import FakeHost, find, fire, texts
except ImportError:  # the phone UI is optional on the desktop
    ft = None  # type: ignore[assignment]

from numbergoup.drawing.fit import Fit
from numbergoup.games.arcade.core import Control, Phase
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.snake import Snake
from numbergoup.palette import DARK, LIGHT
from numbergoup.ui_mobile.arcade.play import OVER, PAUSED, SWIPE, PhonePlay, swipe_control
from numbergoup.ui_mobile.arcade.shelf import PHONE_SHELF, SNAKE, phone_spec_for
from numbergoup.ui_mobile.companion import Companion
from numbergoup.vault import ScryptCost

TODAY = date(2026, 12, 5)
START = datetime(2026, 12, 5, 8, 0, tzinfo=UTC)
PASSWORD = "correct horse battery"  # a test profile's password
QUICK = ScryptCost(n=2**10)


def snake_play() -> PhonePlay:
    play = PhonePlay(SNAKE, seed=1)
    play.width, play.height = 400.0, 400.0
    return play


class SwipeTests(unittest.TestCase):
    def test_a_swipe_points_along_its_longer_side(self) -> None:
        self.assertIs(swipe_control(40, 10), Control.RIGHT)
        self.assertIs(swipe_control(-40, 10), Control.LEFT)
        self.assertIs(swipe_control(5, 40), Control.DOWN)
        self.assertIs(swipe_control(5, -40), Control.UP)
        self.assertIsNone(swipe_control(SWIPE - 1, 0), "too short to count")


class PlayTests(unittest.TestCase):
    def test_a_swipe_sets_snake_off_and_steers(self) -> None:
        play = snake_play()
        self.assertEqual(play.note(), SNAKE.ready)
        play.drag(10, 0)
        self.assertIs(play.game.phase, Phase.READY, "not far enough yet")
        play.drag(SWIPE, 0)
        self.assertIs(play.game.phase, Phase.PLAYING)
        self.assertEqual(play.note(), "")
        play.lift()
        play.drag(0, SWIPE * 3)  # one long drag can make several turns, a swipe at a time
        game = play.game
        assert isinstance(game, Snake)
        self.assertGreaterEqual(len(game.turns), 1)
        self.assertTrue(play.tick(0.5), "it moved")

    def test_pausing_stops_the_clock_and_the_swipes(self) -> None:
        play = snake_play()
        play.drag(SWIPE, 0)
        play.set_paused(True)
        self.assertEqual(play.note(), PAUSED)
        self.assertFalse(play.tick(1.0))
        ticks = play.game.ticks
        play.drag(0, SWIPE)
        self.assertEqual(play.game.ticks, ticks)
        play.set_paused(False)
        self.assertTrue(play.tick(0.1))

    def test_a_game_not_started_cant_be_paused(self) -> None:
        play = snake_play()
        play.set_paused(True)
        self.assertFalse(play.paused)

    def test_the_end_is_reported_once(self) -> None:
        play = snake_play()
        play.drag(SWIPE, 0)
        for _ in range(40):
            play.tick(0.25)
        self.assertTrue(play.game.over, "into the wall")
        self.assertEqual(play.note(), OVER)
        self.assertTrue(play.just_over)
        self.assertFalse(play.just_over)

    def test_frames_a_second_are_counted(self) -> None:
        play = snake_play()
        for _ in range(61):
            play.tick(1 / 60)
        self.assertAlmostEqual(play.fps, 60, delta=1)

    def test_taps_reach_only_a_game_played_by_taps(self) -> None:
        play = snake_play()
        play.tap(200, 200)
        self.assertEqual(play.game.inputs, [], "Snake is swiped")

    def test_the_fit_keeps_the_board_square_and_centred(self) -> None:
        play = snake_play()
        play.width, play.height = 400.0, 800.0
        fit = play.fit()
        self.assertAlmostEqual(fit.left, 8.0)
        self.assertGreater(fit.top, 8.0)
        self.assertAlmostEqual(fit.to_game(*fit.to_screen(3.0, 4.0)).x, 3.0)


class ShelfTests(unittest.TestCase):
    def test_snake_is_on_the_phone_so_far(self) -> None:
        self.assertIs(phone_spec_for(Cabinet.SNAKE), SNAKE)
        self.assertEqual(set(PHONE_SHELF), {Cabinet.SNAKE})
        self.assertIsNone(phone_spec_for(Cabinet.MINES))


class PhoneTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.companion = Companion(
            Path(self._dir.name), cost=QUICK, clock=lambda: TODAY, now=lambda: START
        )
        self.addCleanup(self.companion.lock)
        database, _code = self.companion.store.create("Allo", PASSWORD)
        database.close()
        self.companion.unlock(self.companion.profiles()[0].id, PASSWORD)
        self.changes = 0

        def changed() -> None:
            self.changes += 1

        self.companion.changed = changed


class CompanionGameTests(PhoneTestCase):
    def test_a_finished_game_is_noted_and_synced(self) -> None:
        done = self.companion.finish_game(Cabinet.SNAKE, 12, "", 30.0, won=False)
        self.assertTrue(done.new_best)
        self.assertEqual(self.companion.scores().best(Cabinet.SNAKE), 12)
        self.assertEqual(self.changes, 1, "it asks for a sync")
        self.assertEqual(self.companion.tavern().scores.plays(Cabinet.SNAKE), 1)


@unittest.skipIf(ft is None, "Flet isn't installed")
class CanvasSketchTests(unittest.TestCase):
    def test_every_game_draws_on_the_phone(self) -> None:
        from numbergoup.drawing import bricks, mines, pinball, snake, store
        from numbergoup.games.bricks import Bricks
        from numbergoup.games.mines import Mines
        from numbergoup.games.pinball import Pinball
        from numbergoup.games.store import Store
        from numbergoup.ui_mobile.arcade.canvas import CanvasSketch

        games = [
            (snake.draw, Snake(1)),
            (mines.draw, Mines(1)),
            (bricks.draw, Bricks(1)),
            (pinball.draw, Pinball(1)),
            (store.draw, Store(1)),
        ]
        for colours in (LIGHT, DARK):
            for draw, game in games:
                sketch = CanvasSketch(Fit.of(game.width, game.height, 360, 640, 8), colours)
                draw(sketch, game)  # type: ignore[operator]
                sketch.banner("Swipe to set off", game.width, None)
                self.assertGreater(len(sketch.shapes), 5, type(game).__name__)


@unittest.skipIf(ft is None, "Flet isn't installed")
class GameScreenTests(PhoneTestCase):
    def setUp(self) -> None:
        super().setUp()
        from numbergoup.ui_mobile.views.game_view import GameScreen

        self.host = FakeHost(self.companion)
        self.screen = GameScreen(self.host, SNAKE, seed=1)
        self.screen.play.width, self.screen.play.height = 360.0, 360.0

    def test_it_draws_and_starts_its_clock(self) -> None:
        self.screen.start()
        self.host.page.run_task.assert_called_once()
        self.screen.frame(1 / 60)
        self.assertGreater(len(self.screen.canvas.shapes), 100, "the board, the snake, the note")
        self.assertIn("Swipe to steer", texts(self.screen.control))
        self.screen.stop()

    def test_swipes_play_and_the_end_is_noted(self) -> None:
        play = self.screen.play
        play.drag(SWIPE, 0)
        for _ in range(40):
            self.screen.frame(0.25)
        self.assertTrue(play.game.over)
        self.assertEqual(self.host.toasts[-1], "Game over: 0. Your best is 0.", "into the wall")
        self.assertEqual(self.companion.scores().plays(Cabinet.SNAKE), 1)
        self.assertEqual(self.screen.record.value, f"{play.game.score:,}")
        self.screen.frame(0.25)
        self.assertEqual(len(self.host.toasts), 1, "noted once")

    def test_pause_and_new_game(self) -> None:
        self.screen.play.drag(SWIPE, 0)
        fire(self.screen.pause_button.on_click)
        self.assertTrue(self.screen.play.paused)
        self.assertEqual(self.screen.pause_button.content, "Resume")
        old = self.screen.play
        fire(find(self.screen.control, ft.FilledButton, content="New game").on_click)
        self.assertIsNot(self.screen.play, old)
        self.assertEqual(self.screen.play.width, 360.0, "the same play area")
        self.assertIs(self.screen.play.game.phase, Phase.READY)


@unittest.skipIf(ft is None, "Flet isn't installed")
class TavernGamesTests(PhoneTestCase):
    def test_the_games_are_listed_and_snake_plays(self) -> None:
        from numbergoup.ui_mobile.arcade.shelf import ON_THE_COMPUTER
        from numbergoup.ui_mobile.views.tavern_view import TavernScreen

        host = FakeHost(self.companion)
        self.companion.finish_game(Cabinet.SNAKE, 7, "", 10.0, won=False)
        screen = TavernScreen(host)
        screen.refresh()
        shown = texts(screen.control)
        for cabinet in Cabinet:
            self.assertTrue(any(cabinet.label in words for words in shown), cabinet)
        self.assertIn("Best 7  ·  1 played", shown)
        self.assertIn(f"Not played yet  ·  {ON_THE_COMPUTER}", shown)
        plays = [node for node in _all(screen.control) if isinstance(node, ft.FilledButton)]
        plays = [button for button in plays if button.content == "Play"]
        self.assertEqual([button.disabled for button in plays], [False] + [True] * 5)
        fire(plays[0].on_click)
        self.assertEqual(host.shown[-1], ("game", "snake"))


def _all(control: object) -> list[object]:
    from phone_fakes import walk

    return walk(control)


if __name__ == "__main__":
    unittest.main()
