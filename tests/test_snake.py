"""Tests for Snake's rules."""

from __future__ import annotations

import os
import sys
import unittest
from collections import deque
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.games.arcade.core import Control, Phase, replay
from numbergoup.games.snake import (
    COLUMNS,
    FASTEST_STEPS,
    ROWS,
    START_STEPS,
    Snake,
    Way,
)


def set_off(control: Control = Control.RIGHT, seed: int = 1) -> Snake:
    game = Snake(seed)
    game.press(control)
    game.release(control)
    return game


def tap(game: Snake, control: Control) -> None:
    game.press(control)
    game.release(control)


def run_moves(game: Snake, moves: int) -> None:
    for _ in range(moves * game.steps_per_move):
        game.step()


class SnakeTests(unittest.TestCase):
    def test_a_new_game_waits_in_the_middle(self) -> None:
        game = Snake(1)
        self.assertEqual(list(game.body), [(12, 8), (11, 8), (10, 8)])
        self.assertIs(game.phase, Phase.READY)
        self.assertIsNotNone(game.apple)
        self.assertNotIn(game.apple, game.body)
        for _ in range(100):
            game.step()
        self.assertEqual(game.head, (12, 8), "nothing moves before the first key")
        self.assertEqual(Snake(1).apple, game.apple, "the same seed, the same apple")

    def test_the_first_key_sets_it_off_any_way_but_backwards(self) -> None:
        game = set_off(Control.UP)
        self.assertIs(game.phase, Phase.PLAYING)
        run_moves(game, 1)
        self.assertEqual(game.head, (12, 7))
        backwards = set_off(Control.LEFT)
        run_moves(backwards, 1)
        self.assertEqual(backwards.head, (13, 8), "straight back would bite its neck")
        self.assertFalse(set_off(Control.ACTION).phase is Phase.PLAYING, "only arrows")

    def test_a_click_sets_it_off_the_way_it_faces(self) -> None:
        game = Snake(1)
        way = game.way
        game.point(3.0, 3.0)
        self.assertIs(game.phase, Phase.PLAYING)
        self.assertIs(game.way, way)

    def test_it_moves_a_cell_every_few_steps(self) -> None:
        game = set_off()
        for _ in range(START_STEPS - 1):
            game.step()
        self.assertEqual(game.head, (12, 8))
        game.step()
        self.assertEqual(list(game.body), [(13, 8), (12, 8), (11, 8)])
        self.assertEqual(game.moves_a_second, 8.0)

    def test_two_quick_turns_are_both_made(self) -> None:
        game = set_off()
        tap(game, Control.UP)
        tap(game, Control.LEFT)  # a U-turn, both between moves
        run_moves(game, 2)
        self.assertEqual(list(game.body), [(11, 7), (12, 7), (12, 8)])
        self.assertIs(game.way, Way.LEFT)
        self.assertFalse(game.over)

    def test_turns_back_or_the_same_way_or_too_many_are_ignored(self) -> None:
        game = set_off()
        tap(game, Control.LEFT)  # straight back
        tap(game, Control.RIGHT)  # already going that way
        self.assertEqual(list(game.turns), [])
        tap(game, Control.UP)
        tap(game, Control.DOWN)  # back on the queued turn
        tap(game, Control.LEFT)
        tap(game, Control.DOWN)  # a third: too many ahead
        self.assertEqual(list(game.turns), [Way.UP, Way.LEFT])

    def test_eating_grows_scores_and_moves_the_apple(self) -> None:
        game = set_off()
        game.apple = (13, 8)
        run_moves(game, 1)
        self.assertEqual(game.score, 1)
        self.assertEqual(len(game.body), 4)
        self.assertEqual(game.body[-1], (10, 8), "the tail stayed put")
        self.assertNotIn(game.apple, game.body)
        run_moves(game, 1)
        self.assertEqual(len(game.body), 4, "one cell an apple")

    def test_it_speeds_up_every_few_apples(self) -> None:
        game = set_off()
        game.score = 4
        self.assertEqual(game.steps_per_move, START_STEPS - 1)
        game.score = 1000
        self.assertEqual(game.steps_per_move, FASTEST_STEPS)

    def test_a_wall_ends_it(self) -> None:
        game = set_off()
        run_moves(game, COLUMNS)
        self.assertTrue(game.over)
        self.assertIsNotNone(game.crash)
        assert game.crash is not None
        self.assertEqual((game.crash.cell, game.crash.into), ((COLUMNS, 8), "wall"))
        self.assertEqual(game.head, (COLUMNS - 1, 8), "it stops at the wall")

    def test_biting_itself_ends_it(self) -> None:
        game = set_off()
        game.body = deque([(12, 8), (11, 8), (10, 8), (10, 9), (11, 9), (12, 9), (13, 9)])
        tap(game, Control.DOWN)
        run_moves(game, 1)
        self.assertTrue(game.over)
        assert game.crash is not None
        self.assertEqual((game.crash.cell, game.crash.into), ((12, 9), "self"))

    def test_the_head_may_follow_the_tail_round(self) -> None:
        game = set_off()
        game.apple = (0, 0)
        game.body = deque([(12, 8), (12, 9), (13, 9), (13, 8)])  # a loop, tail just ahead
        run_moves(game, 1)
        self.assertFalse(game.over, "the tail moved out of the way first")
        self.assertEqual(game.head, (13, 8))

    def test_filling_the_grid_wins(self) -> None:
        game = set_off()
        cells = [(x, y) for y in range(ROWS) for x in range(COLUMNS)]
        game.body = deque([(1, 0), (0, 0)] + [c for c in cells if c not in {(0, 0), (1, 0),
                                                                             (2, 0)}])  # fmt: skip
        game.apple = (2, 0)
        run_moves(game, 1)
        self.assertTrue(game.won)
        self.assertTrue(game.over)
        self.assertIsNone(game.apple)

    def test_a_game_replays_exactly(self) -> None:
        live = set_off(seed=99)
        script = {30: Control.DOWN, 75: Control.LEFT, 140: Control.UP, 200: Control.RIGHT}
        for tick in range(400):
            if tick in script:
                tap(live, script[tick])
            live.step()
        again = replay(Snake, 99, live.inputs, live.ticks)
        self.assertEqual(list(again.body), list(live.body))
        self.assertEqual((again.apple, again.score, again.over), (live.apple, live.score,
                                                                   live.over))  # fmt: skip


if __name__ == "__main__":
    unittest.main()
