"""Tests for the snake's stats, its cast and its own rules (in the open world)."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from arcadekit.core import Control, Phase
from snake_worlds import START_CELL, START_ROW, Steady, den, play, put, steps, tap

from numbergoup.games.snake_levels.chunks import DEN_KEY
from numbergoup.games.snake_levels.roam import START_LENGTH, Roam
from numbergoup.games.snake_levels.stats import MOST, ORDER, WINDOW, SnakeStats, for_level
from numbergoup.games.snake_levels.things import Kind, Thing, treasure_crate


class StatsTests(unittest.TestCase):
    def test_hearth_level_one_is_the_plain_snake(self) -> None:
        plain = for_level(1)
        self.assertEqual(plain, SnakeStats())
        self.assertEqual(for_level(0), plain, "never below level 1")
        self.assertEqual((plain.damage, plain.save_chance, plain.growth), (1, 0, 1))
        self.assertEqual(plain.window, WINDOW)

    def test_each_level_raises_the_next_stat_in_turn(self) -> None:
        self.assertEqual(for_level(2), SnakeStats(bite=1, hearth=2))
        self.assertEqual(for_level(6), SnakeStats(1, 1, 1, 1, 1, hearth=6))
        self.assertEqual(
            for_level(7), SnakeStats(bite=2, hide=1, reflex=1, appetite=1, nerve=1, hearth=7)
        )

    def test_the_summary_says_what_hearth_gives(self) -> None:
        self.assertEqual(
            for_level(1).summary, "Hearth 1: the plain snake. Hearth tasks make it stronger"
        )
        self.assertEqual(for_level(3).summary, "Hearth 3: Bite +1 · Hide +1")

    def test_stats_stop_at_their_most(self) -> None:
        top = for_level(99)
        self.assertEqual({name: getattr(top, name) for name in ORDER}, MOST)
        self.assertGreater(top.window, WINDOW)
        self.assertLess(top.notice, SnakeStats().notice)


class ThingTests(unittest.TestCase):
    def test_every_bash_does_at_least_one_damage(self) -> None:
        crate = Thing(Kind.CRATE, (0, 0))
        self.assertFalse(crate.harm(0))
        self.assertTrue(crate.harm(1))

    def test_a_stone_never_breaks(self) -> None:
        stone = Thing(Kind.STONE, (0, 0))
        self.assertFalse(stone.breakable)
        self.assertFalse(any(stone.harm(99) for _ in range(10)))

    def test_toughness_guards_a_treasure_crate(self) -> None:
        treasure = treasure_crate((0, 0))
        for _ in range(10):
            self.assertFalse(treasure.harm(1), "a Bite below its toughness does nothing")
        self.assertEqual(treasure.health, 3)
        self.assertFalse(treasure.harm(2))
        self.assertTrue(treasure.harm(2))
        self.assertGreater(treasure.points, Kind.CRATE.points)

    def test_every_map_character_stands_for_one_kind(self) -> None:
        chars = [kind.char for kind in Kind]
        self.assertEqual(len(chars), len(set(chars)))
        self.assertIs(Kind.from_char("V"), Kind.VACUUM)
        self.assertIsNone(Kind.from_char("?"))


class BumpTests(unittest.TestCase):
    def test_running_into_something_stalls_and_costs_a_cell(self) -> None:
        game = play("    S#")
        steps(game, game.steps_per_move)
        self.assertTrue(game.stalled)
        self.assertEqual(game.bumped, (5, 8))
        self.assertEqual(game.length, START_LENGTH - 1)
        self.assertEqual(game.head, START_CELL)
        self.assertFalse(game.over)

    def test_doing_nothing_keeps_bashing(self) -> None:
        game = play("    S#")
        steps(game, game.steps_per_move)
        steps(game, game.stats.window - 1)
        self.assertEqual(game.length, START_LENGTH - 1, "still in the window")
        steps(game, 1)
        self.assertEqual(game.length, START_LENGTH - 2, "the window ran out: it bashed again")
        self.assertTrue(game.stalled)

    def test_pressing_on_bashes_at_once(self) -> None:
        game = play("    S#")
        steps(game, game.steps_per_move)
        tap(game, Control.RIGHT)
        steps(game, 1)
        self.assertEqual(game.length, START_LENGTH - 2)

    def test_turning_in_the_window_gets_away(self) -> None:
        game = play("    S#")
        steps(game, game.steps_per_move)
        tap(game, Control.UP)
        steps(game, 1)
        self.assertFalse(game.stalled)
        self.assertEqual(game.head, (4, 7))
        self.assertEqual(game.length, START_LENGTH - 1)

    def test_a_turn_back_into_the_neck_is_ignored_in_a_stall(self) -> None:
        game = play("    S#")
        steps(game, game.steps_per_move)
        tap(game, Control.LEFT)
        steps(game, 1)
        self.assertTrue(game.stalled)
        self.assertEqual(game.head, START_CELL)

    def turned_into_a_stone(self, *turns: Control) -> Steady:
        """Return a run heading right that turns (``turns``, quickly) up into a stone."""
        rows = den("    S")
        game = play("    S", more={DEN_KEY: (*rows[: START_ROW - 1], "     #", *rows[START_ROW:])})
        steps(game, game.steps_per_move)  # one cell right: the neck is now to the left
        for control in turns:
            tap(game, control)
        steps(game, game.steps_per_move)
        self.assertTrue(game.stalled)
        self.assertEqual(game.bumped, (5, 7))
        return game

    def test_after_turning_into_something_the_way_it_came_is_still_barred(self) -> None:
        game = self.turned_into_a_stone(Control.UP)
        tap(game, Control.LEFT)  # back into the neck, though it faces up now
        steps(game, 1)
        self.assertFalse(game.over)
        self.assertTrue(game.stalled, "the press is ignored")
        tap(game, Control.RIGHT)  # the way it came from is still a way out
        steps(game, 1)
        self.assertFalse(game.stalled)
        self.assertEqual(game.head, (6, 8))

    def test_a_queued_turn_back_is_dropped_after_a_bump(self) -> None:
        game = self.turned_into_a_stone(Control.UP, Control.LEFT)
        steps(game, 1)
        self.assertFalse(game.over, "the left queued after up would have gone into the neck")
        self.assertTrue(game.stalled)
        self.assertEqual(game.length, START_LENGTH - 1, "and it didn't bash again at once")

    def test_bashing_breaks_a_crate_and_the_snake_goes_on(self) -> None:
        game = play("    Sc")
        steps(game, game.steps_per_move)
        self.assertTrue(game.stalled, "one bash of 1 leaves a crate of 2 standing")
        tap(game, Control.RIGHT)
        steps(game, 1)
        self.assertFalse(game.stalled)
        self.assertIsNone(game.thing_at((5, 8)))
        steps(game, game.steps_per_move)
        self.assertEqual(game.head, (5, 8))

    def test_a_stronger_bite_breaks_it_in_one(self) -> None:
        game = play("    Sc", SnakeStats(bite=1))
        steps(game, game.steps_per_move)
        self.assertFalse(game.stalled)
        self.assertIsNone(game.thing_at((5, 8)))

    def test_a_weak_bite_does_nothing_to_a_treasure_crate(self) -> None:
        game = play("    ST")
        steps(game, game.steps_per_move + 5 * game.stats.window)
        crate = game.thing_at((5, 8))
        assert crate is not None
        self.assertEqual(crate.health, 3)
        strong = play("    ST", SnakeStats(bite=1))
        steps(strong, strong.steps_per_move)
        tap(strong, Control.RIGHT)
        steps(strong, 1)
        self.assertIsNone(strong.thing_at((5, 8)))
        self.assertTrue(strong.has_food((5, 8)), "a treasure crate always leaves an apple")
        self.assertEqual(strong.score, 10)

    def test_running_out_of_length_ends_the_game(self) -> None:
        game = play("    S#")
        steps(game, 2000)
        self.assertTrue(game.over)
        assert game.crash is not None
        self.assertEqual(game.crash.into, "worn")

    def test_hide_saves_length(self) -> None:
        plain, hidden = play("    S#"), play("    S#", SnakeStats(hide=2))
        steps(plain, 150)  # five bumps
        steps(hidden, 150)
        self.assertGreater(hidden.length, plain.length)

    def test_reflex_lengthens_the_window(self) -> None:
        game = play("    S#", SnakeStats(reflex=1))
        steps(game, game.steps_per_move + WINDOW)
        self.assertEqual(game.length, START_LENGTH - 1, "a plain snake would have bashed again")

    def test_running_into_itself_ends_the_game(self) -> None:
        game = play("    S")
        steps(game, 3 * game.steps_per_move)
        for control in (Control.UP, Control.LEFT, Control.DOWN):
            tap(game, control)
            steps(game, game.steps_per_move)
        self.assertTrue(game.over)
        assert game.crash is not None
        self.assertEqual(game.crash.into, "self")


class CastTests(unittest.TestCase):
    def test_an_apple_scores_and_grows_by_appetite(self) -> None:
        for stats, growth in ((SnakeStats(), 1), (SnakeStats(appetite=1), 2)):
            game = play("    Sa", stats)
            steps(game, game.steps_per_move)
            self.assertEqual(game.score, 1)
            self.assertEqual(game.length, START_LENGTH + growth)

    def test_a_cobweb_slows_the_snake_and_tears(self) -> None:
        game = play("    S~")
        fast = game.steps_per_move
        steps(game, fast)
        self.assertGreater(game.steps_per_move, fast)
        self.assertIsNone(game.thing_at((5, START_ROW)))

    def test_a_cobweb_wears_off(self) -> None:
        game = play("    S~")
        fast = game.steps_per_move
        for _ in range(5):
            steps(game, game.steps_per_move)
        self.assertEqual(game.steps_per_move, fast)

    def test_an_enemy_bites_the_tail_then_rests(self) -> None:
        game = play(" r  S", speed=1000)  # the snake stays put while the mouse acts
        mouse = game.enemies[0]
        steps(game, Kind.MOUSE.steps)
        self.assertEqual(game.length, START_LENGTH - 1)
        self.assertGreater(mouse.rest, 0)
        steps(game, Kind.MOUSE.steps * 2)
        self.assertEqual(game.length, START_LENGTH - 1, "it rests before biting again")

    def test_a_moth_takes_the_apple(self) -> None:
        game = play("    S", speed=1000)
        put(game, Thing(Kind.MOTH, (20, 2)))
        game.add_food((21, 2))
        steps(game, Kind.MOTH.steps)
        self.assertFalse(game.has_food((21, 2)))
        self.assertEqual(game.score, 0, "the snake didn't eat it")

    def test_a_beetle_turns_back_at_a_stone(self) -> None:
        game = play("    S", speed=1000)
        beetle = Thing(Kind.BEETLE, (20, 2), way=(1, 0))
        put(game, beetle, Thing(Kind.STONE, (21, 2)))
        steps(game, Kind.BEETLE.steps)
        self.assertEqual((beetle.cell, beetle.way), ((19, 2), (-1, 0)))

    def test_the_vacuum_turns_right_and_takes_apples(self) -> None:
        game = play("    S", speed=1000)
        vacuum = Thing(Kind.VACUUM, (23, 2), way=(1, 0))
        put(game, vacuum, Thing(Kind.STONE, (24, 2)))
        game.add_food((23, 3))
        steps(game, Kind.VACUUM.steps)
        self.assertEqual((vacuum.cell, vacuum.way), ((23, 3), (0, 1)))
        self.assertFalse(game.has_food((23, 3)))

    def test_a_boxed_in_enemy_stays_put(self) -> None:
        game = play("    S", speed=1000)
        bunny = Thing(Kind.BUNNY, (0, 0))
        stones = [Thing(Kind.STONE, cell) for cell in ((1, 0), (0, 1), (-1, 0), (0, -1))]
        put(game, bunny, *stones)
        steps(game, Kind.BUNNY.steps * 3)
        self.assertEqual(bunny.cell, (0, 0))

    def test_a_far_mouse_wanders_and_a_lone_way_is_taken_back(self) -> None:
        game = play("    S", speed=1000)
        mouse = Thing(Kind.MOUSE, (22, 14), way=(1, 0))
        stones = [Thing(Kind.STONE, cell) for cell in ((22, 13), (22, 15), (23, 14))]
        put(game, mouse, *stones)
        steps(game, Kind.MOUSE.steps)
        self.assertEqual(mouse.cell, (21, 14), "only the way back is open")

    def test_a_bite_can_end_the_game(self) -> None:
        game = play(" r  S#")
        steps(game, Kind.MOUSE.steps)  # bumps and bites until there's nothing left
        steps(game, 3000)
        self.assertTrue(game.over)

    def test_setting_off(self) -> None:
        game = Roam(1)
        tap(game, Control.ACTION)
        self.assertIs(game.phase, Phase.READY, "only an arrow or a tap sets it off")
        tap(game, Control.LEFT)
        self.assertIs(game.way.name, "RIGHT", "never straight back")
        tapped = Roam(1)
        tapped.point(3.0, 3.0)
        self.assertIs(tapped.phase, Phase.PLAYING)


if __name__ == "__main__":
    unittest.main()
