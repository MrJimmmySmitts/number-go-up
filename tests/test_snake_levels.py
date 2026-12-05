"""Tests for Snake's levels: the stats, the cast, the rooms and the rules."""

from __future__ import annotations

import os
import random
import sys
import unittest
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from arcadekit.core import Control, Phase, replay

from numbergoup.games.snake import COLUMNS, ROWS
from numbergoup.games.snake_levels.game import LEVEL_POINTS, START_LENGTH, SnakeLevels
from numbergoup.games.snake_levels.generate import START_CELL, generate
from numbergoup.games.snake_levels.rooms import HANDMADE, Goal, Room, read
from numbergoup.games.snake_levels.stats import MOST, ORDER, WINDOW, SnakeStats, for_level
from numbergoup.games.snake_levels.things import Kind, Thing, treasure_crate

OUT_OF_THE_WAY = (0, 0)  # where tests put the apple, unless they want it eaten


def room(row: str, goal: Goal = Goal.APPLES, apples: int = 99, speed: int = 4) -> Room:
    """Return a room that's empty but for ``row``, the start's row (the start is at x 4)."""
    board = tuple(row if y == START_CELL[1] else "" for y in range(ROWS))
    return Room("Test", board, goal, apples=apples, steps=speed)


def play(
    row: str,
    stats: SnakeStats | None = None,
    goal: Goal = Goal.APPLES,
    apples: int = 99,
    speed: int = 4,
) -> SnakeLevels:
    """Return a run of a one-row test room, set off to the right, the apple out of the way."""
    game = SnakeLevels(1, stats, rooms=[room(row, goal, apples, speed)])
    game.apples = [OUT_OF_THE_WAY]
    tap(game, Control.RIGHT)
    return game


def tap(game: SnakeLevels, control: Control) -> None:
    game.press(control)
    game.release(control)


def steps(game: SnakeLevels, count: int) -> None:
    for _ in range(count):
        game.step()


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


class RoomTests(unittest.TestCase):
    def test_the_handmade_rooms_read(self) -> None:
        self.assertEqual(HANDMADE[-1].name, "The robot vacuum")
        for made in HANDMADE:
            with self.subTest(made.name):
                layout = read(made)
                self.assertEqual(layout.start, START_CELL)
                taken = {thing.cell for thing in layout.things}
                x, y = layout.start
                self.assertFalse(taken & {(x - 2, y), (x - 1, y), (x + 1, y)}, "room to set off")
                self.assertTrue(made.aim)
        kinds = {thing.kind for made in HANDMADE for thing in read(made).things}
        self.assertEqual(kinds, set(Kind), "the handmade rooms bring in the whole cast")

    def test_a_bad_map_is_refused(self) -> None:
        good = room("    S")
        bad = [
            Room("Short", good.board[:-1], Goal.APPLES),
            Room("Wide", ("S" + " " * COLUMNS, *good.board[1:]), Goal.APPLES),
            Room("Unknown", ("?", *good.board[1:]), Goal.APPLES),
            Room("No start", ("",) * ROWS, Goal.APPLES),
            Room("Two starts", ("S", *good.board[1:]), Goal.APPLES),
        ]
        for made in bad:
            with self.subTest(made.name), self.assertRaises(ValueError):
                read(made)

    def test_generated_rooms_leave_every_cell_reachable(self) -> None:
        for seed in range(20):
            for depth in (1, 5, 12):
                made = generate(depth, random.Random(seed))
                layout = read(made)
                stones = {t.cell for t in layout.things if t.kind is Kind.STONE}
                with self.subTest(seed=seed, depth=depth):
                    self.assertEqual(layout.start, START_CELL)
                    self.assertEqual(_reachable(stones), _all_cells() - stones)
                    if made.goal is Goal.DOOR:
                        self.assertIn(Kind.DOOR, {t.kind for t in layout.things})

    def test_generated_rooms_get_harder_and_repeat_from_a_seed(self) -> None:
        early, late = generate(1, random.Random(4)), generate(20, random.Random(4))
        self.assertLess(late.steps, early.steps)
        self.assertGreater(late.apples, early.apples)
        self.assertEqual(generate(3, random.Random(9)), generate(3, random.Random(9)))


def _all_cells() -> set[tuple[int, int]]:
    return {(x, y) for x in range(COLUMNS) for y in range(ROWS)}


def _reachable(stones: set[tuple[int, int]]) -> set[tuple[int, int]]:
    seen, todo = {START_CELL}, [START_CELL]
    while todo:
        x, y = todo.pop()
        for cell in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if cell in _all_cells() - stones and cell not in seen:
                seen.add(cell)
                todo.append(cell)
    return seen


class BumpTests(unittest.TestCase):
    def test_a_run_waits_in_the_first_room(self) -> None:
        game = SnakeLevels(1)
        self.assertIs(game.phase, Phase.READY)
        self.assertEqual((game.level, game.length, game.room), (1, START_LENGTH, HANDMADE[0]))
        steps(game, 100)
        self.assertEqual(game.head, START_CELL, "nothing moves before the first key")

    def test_running_into_something_stalls_and_costs_a_cell(self) -> None:
        game = play("    S#")
        steps(game, game.steps_per_move)
        self.assertTrue(game.stalled)
        self.assertEqual(game.bumped, (5, 7))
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
        self.assertEqual(game.head, (4, 6))
        self.assertEqual(game.length, START_LENGTH - 1)

    def test_a_turn_back_into_the_neck_is_ignored_in_a_stall(self) -> None:
        game = play("    S#")
        steps(game, game.steps_per_move)
        tap(game, Control.LEFT)
        steps(game, 1)
        self.assertTrue(game.stalled)
        self.assertEqual(game.head, START_CELL)

    def turned_into_a_stone(self, *turns: Control) -> SnakeLevels:
        """Return a run heading right that turns (``turns``, quickly) up into a stone."""
        board = tuple("     #" if y == 6 else "    S" if y == 7 else "" for y in range(ROWS))
        game = SnakeLevels(1, rooms=[Room("Test", board, Goal.APPLES, apples=99, steps=4)])
        game.apples = [OUT_OF_THE_WAY]
        tap(game, Control.RIGHT)
        steps(game, game.steps_per_move)  # one cell right: the neck is now to the left
        for control in turns:
            tap(game, control)
        steps(game, game.steps_per_move)
        self.assertTrue(game.stalled)
        self.assertEqual(game.bumped, (5, 6))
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
        self.assertEqual(game.head, (6, 7))

    def test_a_queued_turn_back_is_dropped_after_a_bump(self) -> None:
        game = self.turned_into_a_stone(Control.UP, Control.LEFT)
        steps(game, 1)
        self.assertFalse(game.over, "the left queued after up would have gone into the neck")
        self.assertTrue(game.stalled)
        self.assertEqual(game.length, START_LENGTH - 1, "and it didn't bash again at once")

    def test_a_wall_stalls_too(self) -> None:
        game = play("                       S")
        steps(game, game.steps_per_move)
        self.assertTrue(game.stalled)
        self.assertEqual(game.bumped, (COLUMNS, 7))

    def test_bashing_breaks_a_crate_and_the_snake_goes_on(self) -> None:
        game = play("    Sc")
        steps(game, game.steps_per_move)
        self.assertTrue(game.stalled, "one bash of 1 leaves a crate of 2 standing")
        tap(game, Control.RIGHT)
        steps(game, 1)
        self.assertFalse(game.stalled)
        self.assertIsNone(game.thing_at((5, 7)))
        steps(game, game.steps_per_move)
        self.assertEqual(game.head, (5, 7))

    def test_a_stronger_bite_breaks_it_in_one(self) -> None:
        game = play("    Sc", SnakeStats(bite=1))
        steps(game, game.steps_per_move)
        self.assertFalse(game.stalled)
        self.assertIsNone(game.thing_at((5, 7)))

    def test_a_weak_bite_does_nothing_to_a_treasure_crate(self) -> None:
        game = play("    ST")
        steps(game, game.steps_per_move + 5 * game.stats.window)
        crate = game.thing_at((5, 7))
        assert crate is not None
        self.assertEqual(crate.health, 3)
        strong = play("    ST", SnakeStats(bite=1))
        steps(strong, strong.steps_per_move)
        tap(strong, Control.RIGHT)
        steps(strong, 1)
        self.assertIsNone(strong.thing_at((5, 7)))
        self.assertIn((5, 7), strong.apples, "a treasure crate always leaves an apple")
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


class LevelTests(unittest.TestCase):
    def test_an_apple_scores_and_grows_by_appetite(self) -> None:
        for stats, growth in ((SnakeStats(), 1), (SnakeStats(appetite=1), 2)):
            game = play("    S", stats)
            game.apples = [(5, 7)]
            steps(game, game.steps_per_move)
            self.assertEqual((game.score, game.eaten), (1, 1))
            self.assertEqual(game.length, START_LENGTH + growth)
            self.assertEqual(len(game.apples), 1, "a new apple")

    def test_clearing_a_level_scores_the_length_left_and_waits(self) -> None:
        game = play("    S", apples=1)
        game.apples = [(5, 7)]
        steps(game, game.steps_per_move)
        length = START_LENGTH + 1
        self.assertEqual(game.score, 1 + LEVEL_POINTS + length)
        self.assertEqual((game.level, game.length), (2, length), "the length carries over")
        self.assertIs(game.phase, Phase.READY)
        self.assertEqual(game.head, START_CELL)
        self.assertEqual(game.room.name, "Room 1", "generated rooms follow")

    def test_the_door_opens_after_its_apples(self) -> None:
        game = play("    S D", goal=Goal.DOOR, apples=1)
        self.assertFalse(game.door_open)
        game.apples = [(5, 7)]
        steps(game, game.steps_per_move)
        self.assertTrue(game.door_open)
        self.assertEqual(game.level, 1)
        game.apples = [OUT_OF_THE_WAY]
        steps(game, game.steps_per_move)
        self.assertEqual(game.level, 2, "through the door")

    def test_a_locked_door_is_a_wall(self) -> None:
        game = play("    SD", goal=Goal.DOOR, apples=1)
        steps(game, game.steps_per_move)
        self.assertTrue(game.stalled)
        self.assertIsNotNone(game.thing_at((5, 7)))

    def test_beating_every_enemy_clears_the_room(self) -> None:
        game = play("    Sb", goal=Goal.ENEMIES)
        steps(game, game.steps_per_move)
        self.assertEqual(game.level, 2)
        self.assertEqual(game.score, Kind.BUNNY.points + LEVEL_POINTS + START_LENGTH - 1)

    def test_a_cobweb_slows_the_snake_and_tears(self) -> None:
        game = play("    S~")
        fast = game.steps_per_move
        steps(game, fast)
        self.assertGreater(game.steps_per_move, fast)
        self.assertIsNone(game.thing_at((5, 7)))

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
        game.things.append(Thing(Kind.MOTH, (20, 2)))
        game.apples = [(21, 2)]
        steps(game, Kind.MOTH.steps)
        self.assertNotIn((21, 2), game.apples)
        self.assertEqual(len(game.apples), 1, "another apple appears")
        self.assertEqual(game.eaten, 0)

    def test_a_beetle_turns_back_at_a_stone(self) -> None:
        game = play("    S", speed=1000)
        beetle = Thing(Kind.BEETLE, (20, 2), way=(1, 0))
        game.things += [beetle, Thing(Kind.STONE, (21, 2))]
        steps(game, Kind.BEETLE.steps)
        self.assertEqual((beetle.cell, beetle.way), ((19, 2), (-1, 0)))

    def test_the_vacuum_turns_right_and_takes_apples(self) -> None:
        game = play("    S", speed=1000)
        vacuum = Thing(Kind.VACUUM, (23, 2), way=(1, 0))  # at the board's right edge
        game.things.append(vacuum)
        game.apples = [(23, 3)]
        steps(game, Kind.VACUUM.steps)
        self.assertEqual((vacuum.cell, vacuum.way), ((23, 3), (0, 1)))
        self.assertNotIn((23, 3), game.apples)

    def test_a_boxed_in_enemy_stays_put(self) -> None:
        game = play("    S", speed=1000)
        bunny = Thing(Kind.BUNNY, (0, 0))
        game.things += [bunny, Thing(Kind.STONE, (1, 0)), Thing(Kind.STONE, (0, 1))]
        steps(game, Kind.BUNNY.steps * 3)
        self.assertEqual(bunny.cell, (0, 0))

    def test_a_far_mouse_wanders_and_a_lone_way_is_taken_back(self) -> None:
        game = play("    S", speed=1000)
        mouse = Thing(Kind.MOUSE, (22, 14), way=(1, 0))
        game.things += [mouse, Thing(Kind.STONE, (22, 13)), Thing(Kind.STONE, (22, 15))]
        game.things.append(Thing(Kind.STONE, (23, 14)))
        steps(game, Kind.MOUSE.steps)
        self.assertEqual(mouse.cell, (21, 14), "only the way back is open")

    def test_a_bite_can_end_the_game(self) -> None:
        game = play(" r  S#", speed=4)
        steps(game, Kind.MOUSE.steps)  # bumps and bites until there's nothing left
        steps(game, 3000)
        self.assertTrue(game.over)

    def test_setting_off(self) -> None:
        game = SnakeLevels(1)
        tap(game, Control.ACTION)
        self.assertIs(game.phase, Phase.READY, "only an arrow or a tap sets it off")
        tap(game, Control.LEFT)
        self.assertIs(game.way.name, "RIGHT", "never straight back")
        tapped = SnakeLevels(1)
        tapped.point(3.0, 3.0)
        self.assertIs(tapped.phase, Phase.PLAYING)

    def test_a_cobweb_wears_off(self) -> None:
        game = play("    S~")
        fast = game.steps_per_move
        for _ in range(5):
            steps(game, game.steps_per_move)
        self.assertEqual(game.steps_per_move, fast)

    def test_a_run_replays_exactly(self) -> None:
        live = SnakeLevels(7, for_level(4))
        for tick in range(3000):
            if tick % 97 == 0:
                tap(live, (Control.RIGHT, Control.DOWN, Control.LEFT, Control.UP)[tick % 4])
            live.step()
        again = replay(lambda seed: SnakeLevels(seed, for_level(4)), 7, live.inputs, live.ticks)
        self.assertEqual(list(again.body), list(live.body))
        self.assertEqual(
            (again.score, again.level, again.over), (live.score, live.level, live.over)
        )


if __name__ == "__main__":
    unittest.main()
