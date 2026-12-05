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
from typing import Any

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import flet as ft
    from phone_fakes import FakeHost, check, find, fire, texts
except ImportError:  # the phone UI is optional on the desktop
    ft = None  # type: ignore[assignment]

from numbergoup.drawing.fit import Fit
from numbergoup.drawing.sketch import Turned
from numbergoup.games.arcade.core import Control, Phase
from numbergoup.games.arcade.vector import Vec
from numbergoup.games.bricks import Bricks
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.mines import Level, Mines
from numbergoup.games.pinball import Pinball
from numbergoup.games.snake import Snake
from numbergoup.games.store import Store
from numbergoup.games.store_layout import TALL
from numbergoup.palette import DARK, LIGHT
from numbergoup.ui_mobile.arcade.play import OVER, PAUSED, SWIPE, PhonePlay, swipe_control
from numbergoup.ui_mobile.arcade.shelf import (
    BRICKS,
    MINES,
    PHONE_SHELF,
    PINBALL,
    SNAKE,
    phone_spec_for,
)
from numbergoup.ui_mobile.companion import Companion
from numbergoup.vault import ScryptCost
from numbergoup.wording.arcade import clock_text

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
    def test_every_game_is_on_the_phone(self) -> None:
        from numbergoup.ui_mobile.arcade.shelf import STORE, on_phone

        self.assertIs(phone_spec_for(Cabinet.SNAKE), SNAKE)
        self.assertIs(phone_spec_for(Cabinet.MINES), MINES)
        self.assertIs(phone_spec_for(Cabinet.BRICKS), BRICKS)
        self.assertIs(phone_spec_for(Cabinet.PINBALL), PINBALL)
        self.assertIs(phone_spec_for(Cabinet.STORE), STORE)
        self.assertEqual(len(PHONE_SHELF), 5)
        self.assertIsNone(phone_spec_for(Cabinet.SHED), "the Shed has a screen of its own")
        self.assertTrue(all(on_phone(cabinet) for cabinet in Cabinet))


class BricksPlayTests(unittest.TestCase):
    def setUp(self) -> None:
        self.play = PhonePlay(BRICKS, seed=2)
        self.play.width, self.play.height = 360.0, 560.0
        game = self.play.game
        assert isinstance(game, Bricks)
        self.game = game

    def at(self, x: float, y: float = 30.0) -> tuple[float, float]:
        return self.play.fit().to_screen(x, y)

    def test_a_finger_moves_the_paddle_before_the_serve(self) -> None:
        self.assertEqual(self.play.note(), "Tap to serve")
        self.play.steer(*self.at(6.0))
        self.assertAlmostEqual(self.game.paddle.x, 6.0, places=1)
        self.assertIs(self.game.phase, Phase.READY, "steering doesn't serve")

    def test_a_tap_serves_and_the_paddle_follows_the_finger(self) -> None:
        self.play.tap(*self.at(14.0))
        self.assertIs(self.game.phase, Phase.PLAYING)
        self.assertFalse(self.game.serving)
        self.assertEqual(self.play.note(), "")
        self.play.steer(*self.at(22.0))
        self.play.tick(0.5)
        self.assertAlmostEqual(self.game.paddle.x, 22.0, delta=0.5)

    def test_a_pause_ignores_the_finger(self) -> None:
        self.play.tap(*self.at(14.0))
        self.play.set_paused(True)
        before = self.game.paddle.x
        self.play.steer(*self.at(3.0))
        self.play.tick(0.5)
        self.assertEqual(self.game.paddle.x, before)
        snake = snake_play()
        snake.steer(10, 10)
        self.assertEqual(snake.game.inputs, [], "Snake isn't steered by a finger")


class Recorder:
    """A sketch that notes what it's asked to draw."""

    colours = LIGHT

    def __init__(self) -> None:
        self.calls: list[tuple[object, ...]] = []

    def box(self, x: float, y: float, width: float, height: float, **_: object) -> None:
        self.calls.append(("box", x, y, width, height))

    def frame(self, x: float, y: float, width: float, height: float) -> None:
        self.calls.append(("frame", x, y, width, height))

    def placeholder(
        self, x: float, y: float, width: float, height: float, label: str = ""
    ) -> None:
        self.calls.append(("placeholder", x, y, width, height, label))

    def circle(self, centre: Vec, radius: float, **_: object) -> None:
        self.calls.append(("circle", centre, radius))

    def line(self, a: Vec, b: Vec, **_: object) -> None:
        self.calls.append(("line", a, b))

    def pixels(self, units: float) -> float:
        return units * 10

    def points(self, units: float) -> float:
        return units * 7.5

    def text(self, x: float, y: float, words: str, **_: object) -> None:
        self.calls.append(("text", x, y, words))


class TurnedTests(unittest.TestCase):
    def test_across_becomes_down(self) -> None:
        inner = Recorder()
        turned = Turned(inner)
        turned.box(1, 2, 3, 4)
        turned.frame(0, 0, 30, 16)
        turned.placeholder(1, 2, 3, 4, "x")
        turned.circle(Vec(5, 6), 1)
        turned.line(Vec(1, 2), Vec(3, 4))
        turned.text(7, 8, "3")
        self.assertEqual(
            inner.calls,
            [
                ("box", 2, 1, 4, 3),
                ("frame", 0, 0, 16, 30),
                ("placeholder", 2, 1, 4, 3, "x"),
                ("circle", Vec(6, 5), 1),
                ("line", Vec(2, 1), Vec(4, 3)),
                ("text", 8, 7, "3"),
            ],
        )
        self.assertEqual((turned.pixels(2), turned.points(2)), (20, 15))


class MinesPlayTests(unittest.TestCase):
    def play(self, level: Level) -> PhonePlay:
        play = PhonePlay(MINES, seed=3, variant=level.key)
        play.width, play.height = 360.0, 600.0
        return play

    def screen_of(self, play: PhonePlay, cell: tuple[int, int]) -> tuple[float, float]:
        x, y = cell
        across, down = (y, x) if play.turned else (x, y)
        return play.fit().to_screen(across + 0.5, down + 0.5)

    def test_expert_is_turned_on_its_side_and_taps_land_on_the_right_square(self) -> None:
        play = self.play(Level.EXPERT)
        self.assertTrue(play.turned)
        self.assertEqual(play.shown_width, 16)
        fit = play.fit()
        self.assertAlmostEqual(fit.scale, min(344 / 16, 584 / 30))
        play.tap(*self.screen_of(play, (25, 3)))
        game = play.game
        assert isinstance(game, Mines)
        self.assertIn((25, 3), game.uncovered)

    def test_smaller_fields_stay_as_they_are(self) -> None:
        self.assertFalse(self.play(Level.BEGINNER).turned)
        self.assertFalse(self.play(Level.INTERMEDIATE).turned)
        self.assertFalse(snake_play().turned, "Snake never turns")

    def test_a_hold_or_flag_mode_flags(self) -> None:
        play = self.play(Level.BEGINNER)
        game = play.game
        assert isinstance(game, Mines)
        play.hold(*self.screen_of(play, (2, 2)))
        self.assertEqual(game.flags, {(2, 2)})
        play.flagging = True
        play.tap(*self.screen_of(play, (4, 4)))
        self.assertEqual(game.flags, {(2, 2), (4, 4)})
        self.assertFalse(game.uncovered)
        snake = snake_play()
        snake.hold(100, 100)
        self.assertEqual(snake.game.inputs, [], "only a game with flags takes a hold")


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
        from numbergoup.ui_mobile.arcade.canvas import CanvasSketch

        games = [
            (snake.draw, Snake(1)),
            (mines.draw, Mines(1)),
            (bricks.draw, Bricks(1)),
            (pinball.draw, Pinball(1)),
            (store.draw, Store(1)),
            (store.draw, Store(1, TALL)),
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
class EveryScreenTests(PhoneTestCase):
    def test_every_phone_game_opens_and_flet_accepts_its_screen(self) -> None:
        from numbergoup.ui_mobile.views.game_view import GameScreen
        from numbergoup.ui_mobile.views.tavern_view import TavernScreen

        host = FakeHost(self.companion)
        for cabinet, spec in PHONE_SHELF.items():
            screen = GameScreen(host, spec, seed=1)
            screen.play.width, screen.play.height = 360.0, 560.0
            screen.frame(1 / 60)
            check(screen.control)  # (Flet refused an empty difficulty picker on Snake)
            self.assertEqual(screen.variants is not None, bool(spec.variants), cabinet)
        tavern = TavernScreen(host)
        tavern.refresh()
        check(tavern.control)


@unittest.skipIf(ft is None, "Flet isn't installed")
class PinballScreenTests(PhoneTestCase):
    def setUp(self) -> None:
        super().setUp()
        from numbergoup.ui_mobile.views.game_view import GameScreen

        self.host = FakeHost(self.companion)
        self.screen = GameScreen(self.host, PINBALL, seed=1)
        self.screen.play.width, self.screen.play.height = 360.0, 560.0
        game = self.screen.play.game
        assert isinstance(game, Pinball)
        self.game = game

    def button(self, label: str) -> Any:
        for node in _all(self.screen.game_buttons):
            if isinstance(node, ft.GestureDetector) and label in texts(node):
                return node
            if isinstance(node, ft.FilledTonalButton) and node.content == label:
                return node
        raise AssertionError(label)

    def test_each_half_holds_its_flipper_even_both_at_once(self) -> None:
        left, right = self.screen.halves
        fire(left.on_pan_down)
        fire(right.on_pan_down)
        self.assertTrue(self.game.left.held and self.game.right.held)
        fire(left.on_pan_end)  # (a finger lifted after sliding)
        self.assertFalse(self.game.left.held)
        self.assertTrue(self.game.right.held)
        fire(right.on_pan_cancel)  # (a finger lifted without moving)
        self.assertFalse(self.game.right.held)

    def test_launch_pulls_while_held_and_launches_on_letting_go(self) -> None:
        self.assertEqual(self.screen.play.note(), PINBALL.ready)
        launch = self.button("Launch")
        fire(launch.on_pan_down)
        self.screen.frame(0.5)
        self.assertGreater(self.game.pull, 0)
        self.assertEqual(self.screen.play.note(), "")
        fire(launch.on_pan_end)
        self.assertFalse(self.game.serving, "away it goes")

    def test_nudge_and_pause(self) -> None:
        nudge = self.button("Nudge")
        fire(nudge.on_click)
        self.assertEqual(self.game.phase, Phase.PLAYING)
        self.assertEqual(self.game.inputs[-1].control, Control.UP)
        left = self.screen.halves[0]
        fire(left.on_pan_down)
        self.screen.toggle_pause()
        self.assertFalse(self.game.left.held, "a pause lets go")
        fire(left.on_pan_down)
        self.assertFalse(self.game.left.held, "and a paused table ignores fingers")
        fire(left.on_pan_end)


@unittest.skipIf(ft is None, "Flet isn't installed")
class StoreScreenTests(PhoneTestCase):
    def test_the_shop_is_upright_and_played_by_taps(self) -> None:
        from numbergoup.ui_mobile.arcade.shelf import STORE
        from numbergoup.ui_mobile.views.game_view import GameScreen

        host = FakeHost(self.companion)
        screen = GameScreen(host, STORE, seed=3)
        screen.play.width, screen.play.height = 360.0, 480.0
        game = screen.play.game
        assert isinstance(game, Store)
        self.assertIs(game.layout, TALL)
        self.assertFalse(screen.play.turned, "drawn upright, as laid out")
        fit = screen.play.fit()

        def tap(spot: tuple[float, float]) -> None:
            screen.play.tap(*fit.to_screen(*spot))

        tap(TALL.shelves[0].middle)
        self.assertIs(game.phase, Phase.PLAYING, "a tap opens the shop")
        tap(TALL.orders[3].middle)
        self.assertEqual(game.picked, 3, "a tap on Order picks that shelf")
        screen.frame(1 / 60)
        check(screen.control)
        self.assertEqual(screen.score.value, "0")
        game.coin += 9
        game.end()
        screen.frame(1 / 60)
        self.assertTrue(any("Made" in toast or "best" in toast for toast in host.toasts))
        self.assertEqual(self.companion.scores().plays(Cabinet.STORE), 1)


@unittest.skipIf(ft is None, "Flet isn't installed")
class MinesScreenTests(PhoneTestCase):
    def screen(self) -> Any:
        from numbergoup.ui_mobile.views.game_view import GameScreen

        screen = GameScreen(self.host, MINES, seed=5)
        screen.play.width, screen.play.height = 360.0, 600.0
        return screen

    def setUp(self) -> None:
        super().setUp()
        self.host = FakeHost(self.companion)

    def test_a_difficulty_is_picked_and_remembered(self) -> None:
        screen = self.screen()
        self.assertEqual(screen.play.variant, "beginner")
        self.assertIsNotNone(screen.variants)
        screen.pick("expert")
        self.assertEqual(screen.play.variant, "expert")
        self.assertTrue(screen.play.turned)
        self.assertEqual(screen.play.width, 360.0)
        self.assertEqual(self.screen().play.variant, "expert", "a new screen starts there")

    def test_flag_mode_and_the_best_time(self) -> None:
        screen = self.screen()
        self.assertIn(screen.flag_switch, screen.control.controls[4].controls)
        screen.toggle_flagging()
        self.assertTrue(screen.play.flagging)
        screen.new_game()
        self.assertTrue(screen.play.flagging, "Flag mode stays on for the next game")
        screen.toggle_flagging()
        self.assertEqual(screen.record_text(), "–", "no best time yet")
        game = screen.play.game
        assert isinstance(game, Mines)
        game.uncover((0, 0))
        for cell in game.cells():
            if cell not in game.mines:
                game.uncover(cell)
        screen.frame(1.0)
        self.assertTrue(game.won)
        self.assertIn("Cleared in", self.host.toasts[-1])
        self.assertEqual(screen.record.value, clock_text(game.seconds))
        screen.frame(0.1)
        self.assertGreater(len(screen.canvas.shapes), 81, "the field shows when it's won")


@unittest.skipIf(ft is None, "Flet isn't installed")
class TavernGamesTests(PhoneTestCase):
    def test_the_games_are_listed_and_snake_plays(self) -> None:
        from numbergoup.ui_mobile.views.tavern_view import TavernScreen

        host = FakeHost(self.companion)
        self.companion.finish_game(Cabinet.SNAKE, 7, "", 10.0, won=False)
        screen = TavernScreen(host)
        screen.refresh()
        shown = texts(screen.control)
        for cabinet in Cabinet:
            self.assertTrue(any(cabinet.label in words for words in shown), cabinet)
        self.assertIn("Best 7  ·  1 played", shown)
        self.assertIn("Not played yet", shown)
        plays = [node for node in _all(screen.control) if isinstance(node, ft.FilledButton)]
        plays = [button for button in plays if button.content == "Play"]
        self.assertEqual([button.disabled for button in plays], [False] * 6)
        fire(plays[0].on_click)
        self.assertEqual(host.shown[-1], ("game", "snake"))


def _all(control: object) -> list[object]:
    from phone_fakes import walk

    return walk(control)


if __name__ == "__main__":
    unittest.main()
