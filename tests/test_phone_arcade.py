"""Tests for the phone's games: their touches, arcadeshell's screen on the profile, Side Quests.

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
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import flet as ft
    from phone_fakes import FakeHost, check, find, fire, texts
except ImportError:  # the phone UI is optional on the desktop
    ft = None  # type: ignore[assignment]

from arcadekit.core import Control, Phase
from arcadeshell.play import EDGE, PHONE, Play, along
from arcadeshell.records import clock_text
from arcadeshell.spec import GameSpec
from arcanesupplies.week.game import Week
from dungeondelve.classic import Pinball
from dungeondelve.delve.game import Delve
from dungeondelve.table import Table
from expeditions.classic import Snake
from expeditions.wild.expedition import Expedition
from fortuneteller.embed import Reading
from fortuneteller.places import Kind, Place
from magicallocks.embed import Controls
from magicallocks.lock import Lock, Size
from sealbox.keys import ScryptCost
from sketchkit.camera import TAPPABLE
from sketchkit.fit import Fit
from theforge.classic import Bricks
from theforge.court import BrickCourt

from numbergoup.games.arcade.player import Player
from numbergoup.games.arcade.variants import CLASSIC
from numbergoup.games.cabinets import Cabinet
from numbergoup.palette import DEFAULT_THEME, THEMES
from numbergoup.shelf import BRICKS, MINES, PHONE_SHELF, PINBALL, SNAKE, phone_spec_for
from numbergoup.shelf.locks_controls import LocksControls, played_with
from numbergoup.shelf.mines import VAULT
from numbergoup.ui_mobile.companion import Companion

TODAY = date(2026, 12, 5)
START = datetime(2026, 12, 5, 8, 0, tzinfo=UTC)
PASSWORD = "correct horse battery"  # a test profile's password
QUICK = ScryptCost(n=2**10)
PAUSED, OVER, OVER_TAP, ZOOM_IN = PHONE.paused, PHONE.over, PHONE.over_tap, PHONE.zoom_in
MARGIN = 8.0  # (the phone screen's, round an unzoomed game)


def touch_play(
    spec: GameSpec[Any], seed: int | None = None, variant: str = "", player: Any = None
) -> Play:
    """Return a game of ``spec`` played as the phone plays it (for ``player``)."""
    return Play(spec, seed, variant or spec.first_variant(), player, touch=True, margin=MARGIN)


def snake_play() -> Play:
    play = touch_play(SNAKE, seed=1)
    play.width, play.height = 400.0, 400.0
    return play


class AlongTests(unittest.TestCase):
    def test_the_strip_reaches_both_walls_with_room_to_spare(self) -> None:
        self.assertEqual(along(0.0), 0.0)
        self.assertEqual(along(EDGE / 2), 0.0, "the end holds it against the wall")
        self.assertAlmostEqual(along(0.5), 0.5)
        self.assertEqual(along(1.0 - EDGE / 2), 1.0)


class PlayTests(unittest.TestCase):
    def test_a_tap_or_an_arrow_sets_snake_off_and_arrows_steer(self) -> None:
        play = snake_play()
        self.assertEqual(play.note(), SNAKE.touch_ready)
        play.tap(200, 200)
        self.assertIs(play.game.phase, Phase.PLAYING, "a tap sets it off")
        self.assertEqual(play.note(), "")
        play.tap_control(Control.DOWN)
        game = play.game
        assert isinstance(game, Expedition), "the open world first"
        self.assertEqual(len(game.turns), 1)
        self.assertTrue(play.tick(0.5), "it moved")
        other = snake_play()
        other.tap_control(Control.UP)
        self.assertIs(other.game.phase, Phase.PLAYING, "an arrow sets it off too")

    def test_pausing_stops_the_clock_and_the_arrows(self) -> None:
        play = snake_play()
        play.tap_control(Control.RIGHT)
        play.set_paused(True)
        self.assertEqual(play.note(), PAUSED)
        self.assertFalse(play.tick(1.0))
        inputs = len(play.game.inputs)
        play.tap_control(Control.DOWN)
        self.assertEqual(len(play.game.inputs), inputs)
        play.set_paused(False)
        self.assertTrue(play.tick(0.1))

    def test_a_game_not_started_cant_be_paused(self) -> None:
        play = snake_play()
        play.set_paused(True)
        self.assertFalse(play.paused)

    def test_the_end_is_reported_once_and_a_tap_may_start_again(self) -> None:
        play = touch_play(SNAKE, seed=1, variant=CLASSIC)  # it has a wall to end on
        play.width, play.height = 400.0, 400.0
        play.tap_control(Control.RIGHT)
        self.assertFalse(play.restarting)
        for _ in range(40):
            play.tick(0.25)
        self.assertTrue(play.game.over, "into the wall")
        self.assertEqual(play.note(), OVER_TAP)
        self.assertTrue(play.restarting)
        self.assertTrue(play.just_over)
        self.assertFalse(play.just_over)
        pinball = touch_play(PINBALL, seed=1)
        pinball.game.end()
        self.assertEqual(pinball.note(), OVER, "Pinball starts again with New game")
        self.assertFalse(pinball.restarting)

    def test_frames_a_second_are_counted(self) -> None:
        play = snake_play()
        for _ in range(61):
            play.tick(1 / 60)
        self.assertAlmostEqual(play.fps, 60, delta=1)

    def test_taps_reach_only_a_game_played_by_taps(self) -> None:
        play = touch_play(PINBALL, seed=1)
        play.width, play.height = 400.0, 600.0
        play.tap(200, 200)
        self.assertEqual(play.game.inputs, [], "Pinball is held, not tapped")

    def test_the_fit_keeps_the_board_square_and_centred(self) -> None:
        play = snake_play()
        play.width, play.height = 400.0, 800.0
        fit = play.fit()
        self.assertAlmostEqual(fit.left, 8.0)
        self.assertGreater(fit.top, 8.0)
        self.assertAlmostEqual(fit.to_game(*fit.to_screen(3.0, 4.0)).x, 3.0)


class ShelfTests(unittest.TestCase):
    def test_every_game_is_on_the_phone(self) -> None:
        from numbergoup.shelf import FORTUNE_UPRIGHT as FORTUNE
        from numbergoup.shelf import STORE_UPRIGHT as STORE
        from numbergoup.shelf import TOWER_UPRIGHT as TOWER
        from numbergoup.shelf import built

        self.assertIs(phone_spec_for(Cabinet.SNAKE), SNAKE)
        self.assertIs(phone_spec_for(Cabinet.MINES), MINES)
        self.assertIs(phone_spec_for(Cabinet.BRICKS), BRICKS)
        self.assertIs(phone_spec_for(Cabinet.PINBALL), PINBALL)
        self.assertIs(phone_spec_for(Cabinet.STORE), STORE)
        self.assertIs(phone_spec_for(Cabinet.TOWER), TOWER)
        self.assertIs(phone_spec_for(Cabinet.FORTUNE), FORTUNE)
        self.assertEqual(len(PHONE_SHELF), 7)
        self.assertIsNone(phone_spec_for(Cabinet.SHED), "the Shed has a screen of its own")
        self.assertTrue(all(built(cabinet) for cabinet in Cabinet))


class BricksPlayTests(unittest.TestCase):
    def setUp(self) -> None:
        self.play = touch_play(BRICKS, seed=2)
        self.play.width, self.play.height = 360.0, 560.0
        game = self.play.game
        assert isinstance(game, BrickCourt)
        self.game = game

    def at(self, x: float, y: float = 30.0) -> tuple[float, float]:
        return self.play.fit().to_screen(x, y)

    def fraction(self, x: float) -> float:
        """Return where on the strip puts the paddle at ``x``."""
        return EDGE + x / self.game.width * (1 - 2 * EDGE)

    def test_the_strip_moves_the_paddle_before_the_serve(self) -> None:
        self.assertEqual(self.play.note(), "Tap to serve")
        self.play.slide(self.fraction(6.0))
        self.assertAlmostEqual(self.game.paddle.x, 6.0, places=1)
        self.assertIs(self.game.phase, Phase.READY, "sliding doesn't serve")

    def test_a_tap_serves_and_the_paddle_follows_the_strip(self) -> None:
        self.play.tap(*self.at(14.0))
        self.assertIs(self.game.phase, Phase.PLAYING)
        self.assertFalse(self.game.serving)
        self.assertEqual(self.play.note(), "")
        self.play.slide(self.fraction(22.0))
        self.play.tick(0.5)
        self.assertAlmostEqual(self.game.paddle.x, 22.0, delta=0.5)

    def test_a_tap_on_the_strip_serves_too(self) -> None:
        self.play.slide_tap(self.fraction(10.0))
        self.assertIs(self.game.phase, Phase.PLAYING)
        self.assertFalse(self.game.serving)

    def test_a_pause_ignores_the_strip(self) -> None:
        self.play.tap(*self.at(14.0))
        self.play.set_paused(True)
        before = self.game.paddle.x
        self.play.slide(0.1)
        self.play.tick(0.5)
        self.assertEqual(self.game.paddle.x, before)
        snake = snake_play()
        snake.slide(0.5)
        self.assertEqual(snake.game.inputs, [], "Snake has no strip")


class LocksPlayTests(unittest.TestCase):
    def play(self, size: Size) -> Play:
        hold = played_with(MINES, LocksControls.HOLD)
        play = touch_play(hold, seed=3, variant=size.key)
        play.width, play.height = 360.0, 600.0
        return play

    def at(self, play: Play, cell: tuple[int, int]) -> tuple[float, float]:
        x, y = cell
        return play.fit().to_screen(x + 0.5, y + 0.5)

    def lock(self, play: Play) -> Lock:
        game = play.game
        assert isinstance(game, Lock)
        return game

    def test_the_first_tap_opens_then_taps_seal_and_a_hold_dissipates(self) -> None:
        play = self.play(Size.PADLOCK)
        game = self.lock(play)
        play.tap(*self.at(play, (4, 4)))
        self.assertIn((4, 4), game.dissipated, "the first tap dissipates")
        self.assertEqual((game.energy((4, 4)), game.seals), (0, set()), "a quiet patch")
        charged = sorted(c for c in game.cells() if c not in game.dissipated)
        play.tap(*self.at(play, charged[0]))
        self.assertEqual(game.seals, {charged[0]})
        play.tap(*self.at(play, charged[0]))
        self.assertEqual(game.seals, set(), "a second tap takes it off")
        safe = next(c for c in charged if c not in game.traps)
        play.hold(*self.at(play, safe))
        self.assertIn(safe, game.dissipated)
        snake = snake_play()
        snake.hold(100, 100)
        self.assertEqual(snake.game.inputs, [], "only a game whose taps flag takes a hold")

    def test_a_tap_on_a_number_clears_round_it(self) -> None:
        play = self.play(Size.PADLOCK)
        game = self.lock(play)
        play.hold(*self.at(play, (4, 4)))
        number = next(c for c in sorted(game.dissipated) if game.energy(c))
        for trap in (n for n in game.neighbours(number) if n in game.traps):
            play.tap(*self.at(play, trap))
        play.tap(*self.at(play, number))
        around = [n for n in game.neighbours(number) if n not in game.traps]
        self.assertTrue(all(n in game.dissipated for n in around))

    def test_the_trinket_fits_and_bigger_locks_open_zoomed_in(self) -> None:
        trinket = self.play(Size.TRINKET)
        self.assertIsNotNone(trinket.camera)
        trinket.fit()
        assert trinket.camera is not None
        self.assertTrue(trinket.camera.whole and trinket.camera.tappable)
        for size in (Size.CHEST, Size.DOOR, Size.VAULT):
            play = self.play(size)
            fit = play.fit()
            self.assertEqual(fit.scale, TAPPABLE, size)
            assert play.camera is not None
            self.assertFalse(play.camera.whole)

    def test_too_small_to_tap_waits(self) -> None:
        play = self.play(Size.DOOR)
        game = self.lock(play)
        play.zoom(0.1, 180, 300)  # all the way out: the whole field, squares about 11 px
        assert play.camera is not None
        self.assertTrue(play.camera.whole)
        self.assertEqual(play.note(), ZOOM_IN)
        play.hold(*self.at(play, (15, 8)))
        self.assertFalse(game.dissipated, "too small to tap")
        play.zoom(10.0, 180, 300)
        self.assertEqual(play.note(), "")
        play.hold(*self.at(play, (15, 8)))
        self.assertIn((15, 8), game.dissipated)

    def test_dragging_moves_round_the_field(self) -> None:
        play = self.play(Size.DOOR)
        before = play.fit().to_game(180, 300)
        play.pan(-100, 0)
        after = play.fit().to_game(180, 300)
        self.assertAlmostEqual(after.x - before.x, 100 / TAPPABLE)
        play.pan(10_000, 10_000)
        self.assertAlmostEqual(play.fit().to_game(180, 300).x, 0, msg="the edge in the middle")
        self.assertEqual(play.fit().top, 300, "and the top edge, with its rim, too")
        snake = snake_play()
        snake.pan(50, 0)
        snake.zoom(2.0, 100, 100)
        self.assertIsNone(snake.camera, "Snake doesn't zoom or move")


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
        self.assertEqual(self.companion.side_quests().scores.plays(Cabinet.SNAKE), 1)


@unittest.skipIf(ft is None, "Flet isn't installed")
class CanvasSketchTests(unittest.TestCase):
    def test_every_game_draws_on_the_phone(self) -> None:
        from arcanesupplies.classic.layout import TALL
        from arcanesupplies.classic.store import Store
        from arcanesupplies.drawing.game import draw_game as shop
        from dungeondelve.drawing.game import draw_game as delve
        from expeditions.drawing import classic as snake
        from magicallocks.drawing import lock
        from sketchkit.flet.canvas import CanvasSketch
        from sketchkit.flet.shapes import make_all
        from theforge.drawing import classic as bricks

        games = [
            (snake.draw, Snake(1)),
            (lock.draw, Lock(1)),
            (bricks.draw, Bricks(1)),
            (delve, Pinball(1)),
            (delve, Delve(1)),
            (shop, Store(1, TALL)),
            (shop, Week(1, tall=True)),
            (shop, Week(1, 7, tall=True)),
        ]
        for colours in THEMES.values():
            for draw, game in games:
                sketch = CanvasSketch(Fit.of(game.width, game.height, 360, 640, 8), colours)
                draw(sketch, game)  # type: ignore[operator]
                sketch.banner("Tap to set off", game.width, None)
                self.assertGreater(len(make_all(sketch.marks)), 5, type(game).__name__)

    def test_the_map_draws_a_box_a_run_of_squares(self) -> None:
        from magicallocks.drawing import lock
        from sketchkit.flet.canvas import CanvasSketch
        from sketchkit.flet.marks import RECT

        game = Lock(1, Size.DOOR)
        game.seals = {(3, 0), (4, 0)}
        sketch = CanvasSketch(Fit(4.0, 0.0, 0.0), DEFAULT_THEME)
        lock.overview(sketch, game, (0.0, 0.0, 9.0, 14.0))
        boxes = [mark for mark in sketch.marks if mark[0] == RECT and mark[7] is None]
        # The border, then row 0: charged (0-2), sealed (3-4), charged (5-29); then a box a row.
        self.assertEqual(len(boxes), 1 + 3 + 15)
        sealed = boxes[2]
        self.assertEqual(sealed[6], DEFAULT_THEME.amber)
        self.assertAlmostEqual(float(sealed[3] or 0), (2 - 2 * lock.GAP) * 4, places=1)

    def test_what_is_out_of_sight_is_left_out(self) -> None:
        from magicallocks.drawing import lock
        from sketchkit.flet.canvas import CanvasSketch

        game = Lock(1, Size.DOOR)
        whole = CanvasSketch(Fit(40.0, 0.0, 0.0), DEFAULT_THEME)
        lock.draw(whole, game)
        seen = CanvasSketch(Fit(40.0, 0.0, 0.0), DEFAULT_THEME, (0.0, 0.0, 360.0, 560.0))
        lock.draw(seen, game)
        self.assertLess(len(seen.marks), len(whole.marks) / 2, "a 9 by 14 corner of 30 by 16")


@unittest.skipIf(ft is None, "Flet isn't installed")
class GameScreenTests(PhoneTestCase):
    def setUp(self) -> None:
        super().setUp()
        from numbergoup.ui_mobile.views.game_view import game_screen

        self.host = FakeHost(self.companion)
        self.screen = game_screen(self.host, SNAKE, seed=1)
        self.screen.play.width, self.screen.play.height = 360.0, 360.0

    def test_a_still_frame_sends_nothing_and_a_step_sends_the_canvas(self) -> None:
        from unittest import mock

        screen = self.screen
        screen.frame(1 / 60)
        sent: list[object] = []
        board = screen.board
        tiles = board.tiles.canvases()
        controls = [*tiles, board.control, board.overlay, screen.score, screen.time, screen.fps]
        for control in controls:
            object.__setattr__(
                control, "update", mock.Mock(side_effect=lambda c=control: sent.append(c))
            )
        screen.redraw()
        self.assertEqual(sent, [], "nothing changed")
        screen.play.tap(10, 10)  # (sets it off)
        screen.frame(0.5)
        self.assertTrue(any(canvas in sent for canvas in tiles), "the snake moved")
        self.assertNotIn(board.overlay, sent, "Snake has nothing over it")

    def test_it_draws_and_starts_its_clock(self) -> None:
        self.screen.start()
        self.host.page.run_task.assert_called_once()
        self.screen.frame(1 / 60)
        shapes = drawn(self.screen.board)
        self.assertGreater(len(shapes), 100, "the board, the snake, the note")
        self.assertNotIn(SNAKE.touch_help[0], texts(self.screen.control), "behind the help")
        helper = find(self.screen.control, ft.IconButton, icon=ft.Icons.HELP_OUTLINE)
        fire(helper.on_click)
        dialog = self.host.page.show_dialog.call_args.args[0]
        self.assertIsInstance(dialog, ft.AlertDialog)
        self.assertEqual(texts(dialog.content), list(SNAKE.touch_help))
        check(dialog)
        fire(dialog.actions[0].on_click)
        self.host.page.pop_dialog.assert_called_once()
        self.screen.stop()

    def test_the_open_world_takes_the_party_from_the_level(self) -> None:
        from unittest import mock

        from numbergoup.shelf.snake import EXPLORE
        from numbergoup.ui_mobile.views.game_view import game_screen

        self.assertEqual(self.companion.player(Cabinet.SNAKE), Player(1, {}))
        self.companion.set_variant(Cabinet.SNAKE, EXPLORE)
        with mock.patch.object(self.companion, "player", return_value=Player(3)):
            screen = game_screen(self.host, SNAKE, seed=1)
            game = screen.play.game
            assert isinstance(game, Expedition)
            self.assertEqual(game.stats.level, 3)
            screen.new_game()
            self.assertIsInstance(screen.play.game, Expedition, "still the open world")

    def test_the_first_magical_lock_comes_after_the_tour_of_its_modes(self) -> None:
        from arcadeshell.flet.screen import GameScreen

        from numbergoup.shelf import spec_for
        from numbergoup.ui_mobile.views.game_view import game_screen, take_locks_tour

        self.assertIsNone(take_locks_tour(self.host, self.screen, asked=True), "Snake has none")
        spec = spec_for(Cabinet.MINES)
        assert spec is not None
        screen = game_screen(self.host, spec, seed=1)
        assert isinstance(screen, GameScreen)
        self.host.page.overlay = []
        tour = take_locks_tour(self.host, screen, asked=False)
        assert tour is not None
        self.assertEqual(tour.step.value, "1 of 5")
        self.assertEqual(self.host.page.overlay, [tour.cover])
        check(tour.cover)
        tour.close()
        self.assertEqual(self.host.page.overlay, [])
        self.assertIsNone(take_locks_tour(self.host, screen, asked=False), "only once")
        again = take_locks_tour(self.host, screen, asked=True)
        assert again is not None
        again.close()

    def test_a_box_for_each_prize_the_game_earns(self) -> None:
        from dataclasses import replace

        from numbergoup.ui_mobile.views.game_view import game_screen

        screen = game_screen(self.host, replace(SNAKE, prizes=lambda game: game.score), seed=1)
        button = keeper(screen).prizes_button
        assert button is not None
        self.assertEqual(button.content, "Prizes")
        self.assertIs(type(button), type(screen.pause_button), "a real button")
        screen.play.game.score = 2
        screen.frame(1 / 60)
        screen.frame(1 / 60)
        self.assertEqual(self.companion.prizes().boxes_for(Cabinet.SNAKE), 2)
        self.assertEqual(button.content, "Prizes (2)")
        self.assertIn("2 boxes to open", self.host.toasts[-1])
        screen.new_game()
        screen.play.game.score = 1
        screen.frame(1 / 60)
        self.assertEqual(self.companion.prizes().boxes_for(Cabinet.SNAKE), 3)

    def test_a_game_without_prizes_has_no_button(self) -> None:
        from numbergoup.ui_mobile.views.game_view import game_screen

        self.assertIsNone(keeper(game_screen(self.host, MINES, seed=1)).prizes_button)

    def test_the_prizes_pop_up_opens_wears_and_buys(self) -> None:
        from unittest import mock

        from numbergoup.games.prizes.catalogue import BY_KEY

        moss, sand = BY_KEY["snake.moss"], BY_KEY["snake.sand"]
        for _ in range(6):
            self.companion.earn_box(Cabinet.SNAKE)
        popup = keeper(self.screen).show_prizes(Cabinet.SNAKE)
        self.host.page.show_dialog.assert_called_once_with(popup.dialog)
        with mock.patch("numbergoup.service.prizes.pick", return_value=moss):
            for _ in range(6):
                popup.open_box()
        self.assertIn("+1 shard", popup.held.value)
        self.assertTrue(popup.open_button.disabled, "all opened")
        popup.open_box()
        self.assertIn("no Expeditions box", self.host.toasts[-1], "none left to open")
        fire(popup.buttons[sand.key].on_click)
        fire(popup.buttons[sand.key].on_click)
        self.assertEqual(self.companion.prizes().worn_in(Cabinet.SNAKE), {sand.slot: sand})
        self.assertEqual(self.companion.player(Cabinet.SNAKE).worn, {sand.slot: sand})
        fire(popup.buttons[sand.key].on_click)
        self.assertEqual(self.companion.prizes().worn_in(Cabinet.SNAKE), {})
        self.assertTrue(popup.buttons["snake.gold"].disabled, "too dear")
        popup.close()
        self.host.page.pop_dialog.assert_called_once()

    def test_the_arrows_play_and_the_end_is_noted(self) -> None:
        from numbergoup.ui_mobile.views.game_view import game_screen

        self.companion.set_variant(Cabinet.SNAKE, CLASSIC)  # it has a wall to end on
        self.screen = game_screen(self.host, SNAKE, seed=1)
        play = self.screen.play
        pad = self.screen.pad
        assert pad is not None
        row: Any = pad.controls[1]  # (under ↑: ←, ↓, →)
        right = row.controls[2]
        fire(right.on_pan_down)
        self.assertIs(play.game.phase, Phase.PLAYING, "→ sets it off")
        fire(right.on_pan_end)
        for _ in range(40):
            self.screen.frame(0.25)
        self.assertTrue(play.game.over)
        self.assertEqual(self.host.toasts[-1], "Game over: 0. Your best is 0.", "into the wall")
        self.assertEqual(self.companion.scores().plays(Cabinet.SNAKE), 1)
        self.assertEqual(self.screen.record.value, f"{play.game.score:,}")
        self.screen.frame(0.25)
        self.assertEqual(len(self.host.toasts), 1, "noted once")

    def test_pause_and_reset(self) -> None:
        self.screen.play.tap_control(Control.RIGHT)
        fire(self.screen.pause_button.on_click)
        self.assertTrue(self.screen.play.paused)
        self.assertEqual(self.screen.pause_button.content, "Resume")
        old = self.screen.play
        fire(find(self.screen.control, ft.FilledButton, content="Reset").on_click)
        self.assertIsNot(self.screen.play, old)
        self.assertEqual(self.screen.play.width, 360.0, "the same play area")
        self.assertIs(self.screen.play.game.phase, Phase.READY)

    def test_a_tap_on_the_board_once_its_over_plays_again(self) -> None:
        from numbergoup.ui_mobile.views.game_view import game_screen

        self.companion.set_variant(Cabinet.SNAKE, CLASSIC)  # it has a wall to end on
        self.screen = game_screen(self.host, SNAKE, seed=1)
        self.screen.play.width, self.screen.play.height = 360.0, 360.0
        self.screen.play.tap_control(Control.RIGHT)
        for _ in range(40):
            self.screen.frame(0.25)
        old = self.screen.play
        self.assertTrue(old.game.over)
        board: Any = self.screen.touch
        fire(board.on_tap_up, _tap(180, 180))
        self.assertIsNot(self.screen.play, old, "a new game")
        self.assertIs(self.screen.play.game.phase, Phase.PLAYING, "and it's set off")
        self.assertIsNone(self.screen.strip, "Snake has the arrows, not a strip")


@unittest.skipIf(ft is None, "Flet isn't installed")
@unittest.skipIf(ft is None, "Flet isn't installed")
class VaultScreenTests(PhoneTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.host = FakeHost(self.companion)
        self.companion.set_variant(Cabinet.MINES, "ancients")

    def test_the_vault_is_kept_on_this_phone_and_its_buttons_show(self) -> None:
        from magicallocks.vault import START, ZONE, Vault

        from numbergoup.ui_mobile.views.game_view import game_screen, stop_game

        screen = game_screen(self.host, MINES, seed=1)
        vault = screen.play.game
        assert isinstance(vault, Vault)
        bar = keeper(screen).vault
        assert bar is not None
        self.assertTrue(bar.charms.visible and bar.abandon.visible, "the vault is picked")
        middle = (START[0] * ZONE + 30.5, START[1] * ZONE + 30.5)
        vault.point(*middle, alt=False)
        vault.kept()
        changes = self.changes
        stop_game(screen)  # (left: the vault waiting is written)
        self.assertEqual(self.changes, changes, "a vault kept asks for no sync")
        again = game_screen(self.host, MINES, seed=2).play.game
        assert isinstance(again, Vault)
        self.assertEqual(again.dissipated, vault.dissipated, "where it was left")
        self.assertIsNotNone(bar.show_charms())
        self.assertEqual([tool.key for tool in screen.play.tools()],
                         ["ward", "scry", "dowse"],
                         "a button each (and no hearts in Hardcore)")  # fmt: skip
        screen.redraw()
        self.assertTrue(screen.tools.control.visible)
        keeper(screen).remember_variant(MINES, "trinket.standard")
        self.assertFalse(bar.charms.visible, "not the vault: no Charms")

    def test_a_run_pays_shards_which_fill_a_crystal_and_sync(self) -> None:
        from magicallocks.hourglass import MIDDLE, Run

        from numbergoup.ui_mobile.views.game_view import game_screen, stop_game

        self.companion.set_variant(Cabinet.MINES, "hourglass.standard")
        self.companion.earn_shards(4)
        screen = game_screen(self.host, MINES, seed=1)
        run = screen.play.game
        assert isinstance(run, Run)
        button = keeper(screen).unlocks
        assert button is not None
        self.assertEqual((button.button.visible, button.button.content), (True, "Shards · 4"))
        left, top, _side, _side = run.sectors.box(MIDDLE)
        run.point(left + 5.5, top + 5.5)
        for cell in run.sectors.cells(MIDDLE):
            if cell not in run.traps:
                run.dissipate(cell)
        changes = self.changes
        stop_game(screen)  # (left in the middle: it still pays)
        self.assertEqual(self.changes, changes + 1, "and asks for a sync")
        self.assertEqual(self.companion.glass().shards, 5)
        view = button.open()
        assert view is not None
        view.pour(5)
        button.closed()
        self.assertEqual(self.companion.glass().times("longer"), 1)
        again = game_screen(self.host, MINES, seed=2).play.game
        assert isinstance(again, Run)
        self.assertEqual(again.seconds_left, 70)
        keeper(screen).remember_variant(MINES, "trinket.standard")
        self.assertFalse(button.button.visible)

    def test_the_size_and_mode_last_picked_are_where_it_opens(self) -> None:
        from numbergoup.ui_mobile.views.game_view import game_screen

        for variant in ("trinket.zen", "hourglass.standard", "ancients"):
            keeper(game_screen(self.host, MINES, seed=1)).remember_variant(MINES, variant)
            self.assertEqual(game_screen(self.host, MINES, seed=1).play.variant, variant)
        self.companion.set_variant(Cabinet.MINES, "nonsense.zen")
        self.assertEqual(game_screen(self.host, MINES).play.variant, "tutorial.standard")

    def test_abandoning_lets_the_kept_vault_go(self) -> None:
        from magicallocks.vault import START, ZONE, Vault

        from numbergoup.shelf.vaults import mode_name
        from numbergoup.ui_mobile.views.game_view import game_screen

        screen = game_screen(self.host, MINES, seed=1)
        vault = screen.play.game
        assert isinstance(vault, Vault)
        vault.point(START[0] * ZONE + 30.5, START[1] * ZONE + 30.5, alt=False)
        vault.kept()
        keeper(screen).vaults.flush()
        kept_as = mode_name(vault.mode)
        self.assertIsNotNone(self.companion.form(kept_as))
        bar = keeper(screen).vault
        assert bar is not None
        dialog = bar.ask_abandon()
        assert dialog is not None
        _keep_playing, abandon = dialog.actions or []
        abandon.on_click(None)  # type: ignore[attr-defined]
        self.assertIsNone(self.companion.form(kept_as))
        self.assertIsNot(screen.play.game, vault, "a new vault begins")

    def test_a_relic_found_on_the_phone_syncs(self) -> None:
        from magicallocks.relics import RELICS

        changes = self.changes
        self.assertEqual(self.companion.note_relics([RELICS[0].key]), [RELICS[0].key])
        self.assertEqual(self.changes, changes + 1, "it asks for a sync")
        self.assertEqual(self.companion.relics(), [RELICS[0].key])


class BricksScreenTests(PhoneTestCase):
    def test_the_strip_steers_and_a_tap_plays_again(self) -> None:
        from numbergoup.ui_mobile.views.game_view import game_screen

        screen = game_screen(FakeHost(self.companion), BRICKS, seed=2)
        screen.play.width, screen.play.height = 360.0, 560.0
        strip = screen.strip
        assert strip is not None
        self.assertIsNone(screen.pad)
        screen.strip_width = 300.0
        fire(strip.on_pan_down, _tap(30, 20))  # (a tenth of the way along)
        game = screen.play.game
        assert isinstance(game, BrickCourt)
        self.assertLess(game.paddle.x, game.width * 0.1)
        fire(strip.on_pan_update, _tap(270, 20))
        self.assertGreater(game.paddle.x, game.width * 0.9)
        self.assertIs(game.phase, Phase.READY)
        fire(strip.on_tap_up, _tap(150, 20))
        self.assertIs(game.phase, Phase.PLAYING, "a tap on the strip serves")
        game.end()
        screen.frame(1 / 60)
        self.assertEqual(screen.play.note(), OVER_TAP)
        board: Any = screen.touch
        fire(board.on_tap_up, _tap(180, 200))
        self.assertIsNot(screen.play.game, game, "a tap starts again")
        self.assertIs(screen.play.game.phase, Phase.PLAYING, "serving at once")
        check(screen.control)
        self.assertTrue(any(isinstance(node, ft.FilledButton) and node.content == "Reset"
                            for node in _all(screen.control)))  # fmt: skip


def settle(screen: Any) -> None:
    """Run frames until a pinch has ended and the game is drawn at its scale."""
    for _ in range(30):
        screen.frame(1 / 60)


def drawn(board: Any) -> list[Any]:
    """Return every shape on the game's tiles."""
    return [shape for canvas in board.tiles.canvases() for shape in canvas.shapes]


def _pinch(
    fingers: int, scale: float, x: float, y: float, dx: float = 0.0, dy: float = 0.0
) -> Any:
    from types import SimpleNamespace

    return SimpleNamespace(
        pointer_count=fingers,
        scale=scale,
        local_focal_point=SimpleNamespace(x=x, y=y),
        focal_point_delta=SimpleNamespace(x=dx, y=dy),
    )


def _tap(x: float, y: float) -> Any:
    from types import SimpleNamespace

    return SimpleNamespace(local_position=SimpleNamespace(x=x, y=y))


@unittest.skipIf(ft is None, "Flet isn't installed")
class EveryScreenTests(PhoneTestCase):
    def test_every_phone_game_opens_and_flet_accepts_its_screen(self) -> None:
        from numbergoup.ui_mobile.views.game_view import game_screen
        from numbergoup.ui_mobile.views.quests_view import SideQuestsScreen

        host = FakeHost(self.companion)
        for cabinet, spec in PHONE_SHELF.items():
            screen = game_screen(host, spec, seed=1)
            screen.play.width, screen.play.height = 360.0, 560.0
            screen.frame(1 / 60)
            check(screen.control)  # (Flet refused an empty difficulty picker on Snake)
            self.assertEqual(screen.variants is not None, bool(spec.variants), cabinet)
        quests = SideQuestsScreen(host)
        quests.refresh()
        check(quests.control)


@unittest.skipIf(ft is None, "Flet isn't installed")
class PinballScreenTests(PhoneTestCase):
    def setUp(self) -> None:
        super().setUp()
        from numbergoup.ui_mobile.views.game_view import game_screen

        self.host = FakeHost(self.companion)
        self.screen = game_screen(self.host, PINBALL, seed=1)
        self.screen.play.width, self.screen.play.height = 360.0, 560.0
        game = self.screen.play.game
        assert isinstance(game, Delve), "Delve first"
        self.game: Table = game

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
        self.assertEqual(self.screen.play.note(), PINBALL.touch_ready)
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
class ForgeScreenTests(PhoneTestCase):
    def test_the_forge_plays_and_quench_cools_the_ball(self) -> None:
        from theforge.forge.game import Forge
        from theforge.modes import FORGE

        from numbergoup.ui_mobile.views.game_view import game_screen

        self.companion.set_variant(Cabinet.BRICKS, FORGE)
        screen = game_screen(FakeHost(self.companion), BRICKS, seed=1)
        screen.play.width, screen.play.height = 360.0, 560.0
        game = screen.play.game
        assert isinstance(game, Forge)
        screen.play.tap(10, 10)
        self.assertFalse(game.serving, "a tap serves")
        game.away = game.stats.heat_steps * 2
        quench = next(
            node
            for node in _all(screen.game_buttons)
            if isinstance(node, ft.FilledTonalButton) and node.content == "Quench"
        )
        fire(quench.on_click)
        self.assertEqual(game.heat, 0)
        self.assertEqual(game.quenches, 2)


@unittest.skipIf(ft is None, "Flet isn't installed")
class StoreScreenTests(PhoneTestCase):
    def test_the_shop_is_upright_and_played_by_taps(self) -> None:
        from numbergoup.shelf import STORE_UPRIGHT as STORE
        from numbergoup.ui_mobile.views.game_view import game_screen

        host = FakeHost(self.companion)
        screen = game_screen(host, STORE, seed=3)
        screen.play.width, screen.play.height = 360.0, 480.0
        game = screen.play.game
        assert isinstance(game, Week)
        layout = game.layout
        self.assertTrue(layout.touch)
        self.assertGreater(game.height, game.width, "upright")
        fit = screen.play.fit()

        def tap(spot: tuple[float, float]) -> None:
            screen.play.tap(*fit.to_screen(*spot))

        tap(layout.shelves[0].middle)
        self.assertIs(game.phase, Phase.PLAYING, "a tap opens the shop")
        tap(layout.orders[2].middle)
        self.assertEqual(game.picked, 2, "a tap on Rush picks that shelf")
        screen.frame(1 / 60)
        check(screen.control)
        game.shop.coin += 9
        game.end()
        screen.frame(1 / 60)
        self.assertTrue(any("Made" in toast or "best" in toast for toast in host.toasts))
        self.assertEqual(self.companion.scores().plays(Cabinet.STORE), 1)


@unittest.skipIf(ft is None, "Flet isn't installed")
class FortuneScreenTests(PhoneTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.host = FakeHost(self.companion)

    def screen(self, variant: str = "") -> tuple[Any, Reading]:
        """Return a game's screen and the reading on it, on a phone upright."""
        from numbergoup.shelf import FORTUNE_UPRIGHT as FORTUNE
        from numbergoup.ui_mobile.views.game_view import game_screen

        if variant:
            self.companion.set_variant(Cabinet.FORTUNE, variant)
        screen = game_screen(self.host, FORTUNE, seed=3)
        screen.play.width, screen.play.height = 360.0, 640.0
        game = screen.play.game
        assert isinstance(game, Reading)
        self.assertTrue(game.layout.upright)
        return screen, game

    def test_a_card_is_dragged_to_a_cell(self) -> None:
        screen, game = self.screen("freecell")
        fit, layout = screen.play.fit(), game.layout
        column, cell = Place(Kind.COLUMN, 0), Place(Kind.CELL, 2)
        card = game.table[column].cards[-1]
        start = layout.box(layout.corners(game.table, column)[-1]).middle
        self.assertTrue(screen.play.grab(*fit.to_screen(*start)))
        end = fit.to_screen(*layout.box(layout.spots[cell]).middle)
        screen.play.drag(*end)
        screen.frame(1 / 60)
        check(screen.control)
        screen.play.drop(*end)
        self.assertEqual(game.table[cell].cards, (card,))

    def test_the_card_back_picked_is_kept_on_this_phone(self) -> None:
        self.assertEqual(self.companion.card_back(), "")
        _screen, game = self.screen()
        self.assertEqual(game.teller.level, 1, "the character's level")
        game.teller.keep("moon")
        self.assertEqual(self.companion.card_back(), "moon")
        _screen, again = self.screen()
        self.assertEqual(again.teller.back, "moon")
        self.assertEqual(again.teller.picked.key, "stars", "not open at level 1")

    def test_a_win_is_noted_with_its_time(self) -> None:
        screen, game = self.screen("klondike3")
        game.start()
        game.won = True
        game.end()
        screen.frame(1 / 60)
        scores = self.companion.scores()
        self.assertEqual(scores.plays(Cabinet.FORTUNE), 1)
        self.assertEqual(len(self.host.toasts), 1)
        self.assertNotIn("Better luck", self.host.toasts[0])


@unittest.skipIf(ft is None, "Flet isn't installed")
class LocksScreenTests(PhoneTestCase):
    def screen(self) -> Any:
        from numbergoup.ui_mobile.views.game_view import game_screen

        screen = game_screen(self.host, MINES, seed=5)
        screen.play.width, screen.play.height = 360.0, 600.0
        return screen

    def setUp(self) -> None:
        super().setUp()
        self.host = FakeHost(self.companion)

    def test_a_size_is_picked_and_remembered(self) -> None:
        screen = self.screen()
        self.assertEqual(screen.play.variant, "tutorial.standard", "new players: the tutorial")
        self.assertIsNotNone(screen.variants)
        screen.pick("expert")
        game = screen.play.game
        assert isinstance(game, Lock)
        self.assertIs(game.size, Size.DOOR, "open to a new character")
        self.assertEqual(screen.play.variant, "expert")
        self.assertIsNotNone(screen.play.camera)
        self.assertEqual(screen.play.width, 360.0)
        self.assertEqual(self.screen().play.variant, "expert", "a new screen starts there")

    def test_a_tap_opens_until_hold_to_open_is_picked(self) -> None:
        self.companion.set_variant(Cabinet.MINES, "beginner.standard")
        for choice, opens in ((LocksControls.STANDARD, True), (LocksControls.HOLD, False)):
            self.companion.set_locks_controls(choice)
            play = self.screen().play
            game = play.game
            game.point(4.5, 4.5, alt=False)  # (the first touch opens, either way)
            cell = next(c for c in game.cells() if c not in game.dissipated | game.traps)
            at = play.fit().to_screen(cell[0] + 0.5, cell[1] + 0.5)
            play.tap(*at)
            self.assertEqual(cell in game.dissipated, opens, choice)
            self.assertEqual(cell in game.seals, not opens, choice)

    def test_the_tutorial_teaches_the_controls_picked(self) -> None:
        taught = set()
        for choice in LocksControls:
            self.companion.set_locks_controls(choice)
            taught.add(self.screen().play.game.controls)
        self.assertEqual(taught, {Controls.TAP, Controls.HOLD_TAP})

    def test_the_compendium_opens_in_every_mode(self) -> None:
        from numbergoup.ui_mobile.views.game_view import PhoneKeeper

        for variant in ("trinket.standard", "ancients.standard", "hourglass.standard"):
            self.companion.set_variant(Cabinet.MINES, variant)
            keeper = self.screen().host
            assert isinstance(keeper, PhoneKeeper)
            assert keeper.compendium is not None
            self.assertTrue(keeper.compendium.button.visible, variant)
            opened = keeper.compendium.open()
            assert opened is not None
            check(opened)

    def test_a_finished_lesson_is_noted_nowhere(self) -> None:
        from numbergoup.ui_mobile.views.game_view import PhoneKeeper

        screen = self.screen()
        keeper = screen.host
        assert isinstance(keeper, PhoneKeeper)
        game = screen.play.game
        with mock.patch.object(game, "won", True):
            said = keeper.finished(MINES, game, "tutorial.standard")
        self.assertIn("The Vault is next", said)
        self.assertEqual(self.screen().play.variant, VAULT, "and it is")
        self.assertEqual(self.companion.scores().plays(Cabinet.MINES), 0, "practice only")

    def test_the_map_pinching_and_the_best_time(self) -> None:
        self.companion.finish_game(Cabinet.MINES, 381, "expert", 300.0, won=True)
        screen = self.screen()
        screen.pick("expert")
        screen.frame(1 / 60)
        board = screen.board
        near_sight = len(drawn(board))
        self.assertLess(len(board.overlay.shapes), 4, "no map over the play")
        screen.toggle_map()
        screen.frame(1 / 60)
        self.assertGreater(len(board.overlay.shapes), 3, "the map, a screen of its own")
        self.assertLess(len(board.overlay.shapes), 60, "a box a run of squares, not a square")
        self.assertFalse(board.game.visible, "in place of the play")
        screen.toggle_map()
        screen.frame(1 / 60)
        self.assertTrue(board.game.visible)
        fire(screen.touch.on_scale_start, None)
        fire(screen.touch.on_scale_update, _pinch(2, 0.25, 180, 300))
        self.assertTrue(screen.play.camera.whole, "pinched all the way out")
        self.assertEqual(screen.play.note(), ZOOM_IN)
        settle(screen)
        far = drawn(board)  # (Magical Locks 0.8: too far out to touch, drawn as the map is)
        self.assertLess(len(far), 120, "the 480 stones in runs of one colour, not one by one")
        self.assertLess(len(far), near_sight, "cheaper than the stones near sight")
        self.assertTrue(any(type(shape).__name__ == "Line" for shape in far), "the gaps, as lines")
        fire(screen.touch.on_scale_update, _pinch(2, 4.0, 180, 300))
        self.assertTrue(screen.play.camera.tappable)
        settle(screen)
        old = screen.play.fit().left
        shapes = drawn(board)
        fire(screen.touch.on_scale_update, _pinch(1, 4.0, 180, 300, dx=-40))
        self.assertAlmostEqual(screen.play.fit().left, old - 40, msg="one finger drags")
        screen.frame(1 / 60)
        self.assertAlmostEqual(board.tiles.control.left, round(old - 40, 1), msg="the tiles move")
        kept = set(map(id, shapes)) & set(map(id, drawn(board)))
        self.assertGreater(len(kept), len(shapes) / 2, "and keeps the squares it had")
        check(screen.control)
        screen.pick("beginner")
        self.assertEqual(screen.record_text(), "–", "no best time yet")
        game = screen.play.game
        assert isinstance(game, Lock)
        game.dissipate((0, 0))
        for cell in game.cells():
            if cell not in game.traps:
                game.dissipate(cell)
        screen.frame(1.0)
        self.assertTrue(game.won)
        self.assertIn("Cleared in", self.host.toasts[-1])
        self.assertEqual(screen.record.value, clock_text(game.seconds))
        screen.frame(0.1)
        self.assertGreater(len(drawn(screen.board)), 81, "the field shows when it's won")


@unittest.skipIf(ft is None, "Flet isn't installed")
class SideQuestsGamesTests(PhoneTestCase):
    def test_the_games_are_listed_and_snake_plays(self) -> None:
        from numbergoup.ui_mobile.views.quests_view import SideQuestsScreen

        host = FakeHost(self.companion)
        self.companion.finish_game(Cabinet.SNAKE, 7, "", 10.0, won=False)
        screen = SideQuestsScreen(host)
        screen.refresh()
        shown = texts(screen.control)
        for cabinet in Cabinet:
            self.assertTrue(any(cabinet.label in words for words in shown), cabinet)
        self.assertIn("Best 7  ·  1 played", shown)
        self.assertIn("Not played yet", shown)
        plays = [node for node in _all(screen.control) if isinstance(node, ft.FilledButton)]
        plays = [button for button in plays if button.content == "Play"]
        self.assertEqual([button.disabled for button in plays], [False] * len(Cabinet))
        fire(plays[0].on_click)
        self.assertEqual(host.shown[-1], ("game", "snake"))


def keeper(screen: Any) -> Any:
    """Return the app's side of a game screen (the Prizes button is its)."""
    from numbergoup.ui_mobile.views.game_view import PhoneKeeper

    assert isinstance(screen.host, PhoneKeeper)
    return screen.host


def _all(control: object) -> list[object]:
    from phone_fakes import walk

    return walk(control)


if __name__ == "__main__":
    unittest.main()
