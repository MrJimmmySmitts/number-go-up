"""Tests for Minesweeper's rules."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.games.arcade.core import Phase, replay
from numbergoup.games.mines import Level, Mines

# A 9 x 9 field with mines in the top-left corner and one in the middle-right:
#   M M . . . . . . .
#   M . . . . . . . .
#   . . . . . . . . .
#   ...
#   . . . . . . . M .   (row 4)
CORNER = frozenset({(0, 0), (1, 0), (0, 1), (8, 4)})


def field(mines: frozenset[tuple[int, int]] = CORNER) -> Mines:
    """Return a started beginner game with ``mines`` laid by hand."""
    game = Mines(1)
    game.mines = mines
    game.start()
    return game


class LevelTests(unittest.TestCase):
    def test_the_three_classic_sizes(self) -> None:
        self.assertEqual(
            [(lv.columns, lv.rows, lv.mines) for lv in Level],
            [(9, 9, 10), (16, 16, 40), (30, 16, 99)],
        )
        self.assertIs(Level.from_key("expert"), Level.EXPERT)
        self.assertIs(Level.from_key("nightmare"), Level.BEGINNER)
        game = Mines(1, Level.EXPERT)
        self.assertEqual((game.width, game.height, game.safe_cells), (30, 16, 381))


class MinesTests(unittest.TestCase):
    def test_the_first_click_is_safe_and_starts_the_clock(self) -> None:
        for seed in range(40):
            game = Mines(seed)
            self.assertFalse(game.laid)
            game.step()
            self.assertEqual(game.ticks, 0)
            game.point(4.5, 4.5, alt=False)
            self.assertNotIn((4, 4), game.mines, f"seed {seed}")
            self.assertEqual(len(game.mines), 10)
            self.assertIs(game.phase, Phase.PLAYING)
            self.assertIn((4, 4), game.uncovered)

    def test_flagging_first_doesnt_lay_mines_or_start_the_clock(self) -> None:
        game = Mines(3)
        game.point(2.2, 7.9, alt=True)
        self.assertEqual(game.flags, {(2, 7)})
        self.assertEqual(game.mines_left, 9)
        self.assertFalse(game.laid)
        self.assertIs(game.phase, Phase.READY)
        game.point(2.2, 7.9, alt=True)
        self.assertEqual(game.flags, set(), "a second flag takes it off")

    def test_counts_and_spreading(self) -> None:
        game = field()
        self.assertEqual((game.count((1, 1)), game.count((2, 0)), game.count((5, 5))), (3, 1, 0))
        game.uncover((5, 5))
        self.assertNotIn((0, 0), game.uncovered)
        self.assertIn((2, 0), game.uncovered, "the empty patch spreads to its numbered edge")
        self.assertIn((1, 1), game.uncovered)
        self.assertNotIn((8, 4), game.uncovered)
        self.assertEqual(game.score, len(game.uncovered))
        self.assertTrue(game.won, "so few mines: the one patch was the whole field")

    def test_counts_follow_the_mines_when_theyre_laid_again(self) -> None:
        game = field()
        self.assertEqual(game.count((1, 1)), 3)
        game.mines = frozenset({(2, 2)})
        self.assertEqual(game.count((1, 1)), 1, "worked out afresh for the new field")

    def test_a_flag_protects_its_square(self) -> None:
        game = field()
        game.flag((0, 0))
        game.uncover((0, 0))
        self.assertFalse(game.over)
        game.uncover((2, 2))
        game.flag((2, 2))
        self.assertNotIn((2, 2), game.flags, "an uncovered square can't be flagged")

    def test_uncovering_a_mine_ends_it(self) -> None:
        game = field()
        game.uncover((8, 4))
        self.assertTrue(game.over)
        self.assertFalse(game.won)
        self.assertEqual(game.blown, (8, 4))
        game.uncover((5, 5))
        self.assertEqual(game.uncovered, set(), "nothing more once it's over")

    def test_chording_uncovers_the_rest_around_a_satisfied_number(self) -> None:
        game = field(frozenset({(0, 0), (8, 8), (8, 0), (0, 8)}))
        game.uncover((1, 1))
        self.assertEqual(game.uncovered, {(1, 1)})
        game.point(1.5, 1.5, alt=False)  # one mine around, no flags yet: nothing happens
        self.assertEqual(game.uncovered, {(1, 1)})
        game.flag((0, 0))
        game.point(1.5, 1.5, alt=True)  # either button chords
        self.assertTrue({(0, 1), (1, 0), (2, 2), (2, 0)} <= game.uncovered)
        self.assertNotIn((0, 0), game.uncovered)
        self.assertIsNone(game.blown)
        self.assertTrue(game.won, "an empty neighbour spread across the rest")

    def test_chording_with_a_wrong_flag_sets_a_mine_off(self) -> None:
        game = field(frozenset({(0, 0), (8, 8), (8, 0), (0, 8)}))
        game.uncover((1, 1))
        game.flag((2, 2))  # wrong: the mine is at (0, 0)
        game.chord((1, 1))
        self.assertTrue(game.over)
        self.assertEqual(game.blown, (0, 0))

    def test_chording_with_more_flags_than_the_number_clears_too(self) -> None:
        game = field(frozenset({(0, 0), (8, 8), (8, 0), (0, 8)}))
        game.uncover((1, 1))
        game.flag((0, 0))
        game.flag((2, 2))  # one too many (and wrong: no mine there)
        game.chord((1, 1))
        self.assertIn((0, 1), game.uncovered, "two flags round a 1 is at least enough")
        self.assertNotIn((2, 2), game.uncovered, "a flagged square is left alone")
        self.assertFalse(game.over)

    def test_uncovering_every_safe_square_wins_and_flags_the_mines(self) -> None:
        game = field()
        for cell in game.cells():
            if cell not in game.mines:
                game.uncover(cell)
        self.assertTrue(game.won)
        self.assertTrue(game.over)
        self.assertEqual(game.flags, set(CORNER))
        self.assertEqual((game.score, game.mines_left), (game.safe_cells, 0))

    def test_a_click_outside_the_field_is_ignored(self) -> None:
        game = Mines(1)
        game.point(9.2, 3.0, alt=False)
        self.assertFalse(game.laid)

    def test_the_clock_runs_while_playing(self) -> None:
        game = field()
        for _ in range(240):
            game.step()
        self.assertAlmostEqual(game.seconds, 2.0)

    def test_a_game_replays_exactly(self) -> None:
        live = Mines(77, Level.INTERMEDIATE)
        live.point(8.5, 8.5, alt=False)
        for cell in sorted(live.cells()):
            if cell not in live.mines and cell not in live.uncovered:
                live.point(cell[0] + 0.5, cell[1] + 0.5, alt=False)
                live.step()
                break
        again = replay(lambda seed: Mines(seed, Level.INTERMEDIATE), 77, live.inputs, live.ticks)
        self.assertEqual((again.mines, again.uncovered), (live.mines, live.uncovered))


if __name__ == "__main__":
    unittest.main()
