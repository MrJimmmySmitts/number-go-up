"""Tests for the Library and the upgrades its blueprints buy: rules, services and syncing."""

from __future__ import annotations

import os
import random
import sys
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from itertools import count
from pathlib import Path
from typing import Any

os.environ.setdefault("NUMBERGOUP_SILENT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.domain.errors import UserError
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.games import taproom
from numbergoup.games.forge import Metal, Quality
from numbergoup.games.ledger import Entry
from numbergoup.games.library import (
    DOWN,
    GAME,
    GAP,
    LEFT,
    MOST_SOLVES,
    RIGHT,
    SOLVE,
    UP,
    Puzzle,
    Tome,
    build,
    daily_solves,
    solved_board,
    why_not_keep,
)
from numbergoup.games.taproom import Room
from numbergoup.games.upgrades import Upgrade, why_not_upgrade
from numbergoup.service.book import Book
from numbergoup.service.hub import TOPIC_TAPROOM
from numbergoup.service.library import NOT_BUILT, NOT_SOLVED
from numbergoup.storage.database import Database

START = datetime(2026, 12, 3, 8, 0, tzinfo=UTC)
NUMBERS = count()


def at(hours: float) -> datetime:
    return START + timedelta(hours=hours)


def solve(hours: float, tome: object = "primer", moves: object = 30, uid: str = "") -> Entry:
    return Entry(GAME, SOLVE, at(hours), {"tome": tome, "moves": moves}, uid)


def solvable(tiles: list[int], size: int) -> bool:
    """Return whether a board can be put in order (the usual parity rule)."""
    numbers = [tile for tile in tiles if tile != GAP]
    flips = sum(1 for i, a in enumerate(numbers) for b in numbers[i + 1 :] if a > b)
    if size % 2:
        return flips % 2 == 0
    gap_row_from_bottom = size - tiles.index(GAP) // size
    return (flips + gap_row_from_bottom) % 2 == 1


class PuzzleTests(unittest.TestCase):
    def board(self, *tiles: int) -> Puzzle:
        return Puzzle(Tome.PRIMER, list(tiles))

    def test_a_board_in_order_is_solved_and_nothing_slides(self) -> None:
        puzzle = self.board(*solved_board(3))
        self.assertEqual(solved_board(3), (1, 2, 3, 4, 5, 6, 7, 8, GAP))
        self.assertTrue(puzzle.solved)
        self.assertEqual((puzzle.size, puzzle.gap, puzzle.in_place()), (3, 8, 8))
        self.assertFalse(puzzle.slide(7), "nothing moves once it's solved")
        self.assertEqual(puzzle.moves, 0)

    def test_sliding_one_block_or_a_whole_run(self) -> None:
        puzzle = self.board(GAP, 1, 2, 3, 4, 5, 6, 7, 8)
        self.assertFalse(puzzle.can_slide(4), "not in line with the gap")
        self.assertFalse(puzzle.can_slide(0), "the gap itself")
        self.assertFalse(puzzle.can_slide(9), "off the board")
        self.assertTrue(puzzle.slide(2))  # the row pushes left, as one move
        self.assertEqual(puzzle.tiles, [1, 2, GAP, 3, 4, 5, 6, 7, 8])
        self.assertTrue(puzzle.slide(8))  # the column pushes up
        self.assertEqual(puzzle.tiles, [1, 2, 5, 3, 4, 8, 6, 7, GAP])
        self.assertTrue(puzzle.slide(6))  # and back along the bottom row, rightwards
        self.assertEqual(puzzle.tiles, [1, 2, 5, 3, 4, 8, GAP, 6, 7])
        self.assertTrue(puzzle.slide(0))  # down the left column
        self.assertEqual(puzzle.tiles, [GAP, 2, 5, 1, 4, 8, 3, 6, 7])
        self.assertEqual(puzzle.moves, 4)

    def test_arrow_keys_move_the_block_next_to_the_gap(self) -> None:
        puzzle = self.board(1, 2, 3, 4, GAP, 5, 6, 7, 8)
        self.assertTrue(puzzle.nudge(LEFT))  # the block right of the gap moves left
        self.assertEqual(puzzle.tiles, [1, 2, 3, 4, 5, GAP, 6, 7, 8])
        self.assertEqual(puzzle.moves, 1)
        puzzle = self.board(1, 2, 3, 4, 5, 6, 7, 8, GAP)
        self.assertIsNone(puzzle.source(LEFT), "nothing right of a gap in the corner")
        self.assertIsNone(puzzle.source(UP))
        self.assertEqual((puzzle.source(RIGHT), puzzle.source(DOWN)), (7, 5))
        nearly = self.board(1, 2, 3, 4, 5, 6, 7, GAP, 8)
        self.assertTrue(nearly.nudge(LEFT))
        self.assertTrue(nearly.solved)
        self.assertFalse(nearly.nudge(RIGHT), "solved: no more moves")

    def test_fresh_boards_are_mixed_solvable_and_unsolved(self) -> None:
        rng = random.Random(7)
        for tome in Tome:
            for _ in range(60):
                puzzle = Puzzle.scrambled(tome, rng)
                self.assertFalse(puzzle.solved)
                self.assertEqual(puzzle.moves, 0)
                self.assertEqual(sorted(puzzle.tiles), sorted(solved_board(tome.size)))
                self.assertTrue(solvable(puzzle.tiles, tome.size), puzzle.tiles)

    def test_mixing_again_when_a_walk_ends_where_it_began(self) -> None:
        class RoundAndRound(random.Random):
            """Walks the gap round one 2x2 square: 12 moves put the board back in order."""

            loop = (DOWN, RIGHT, UP, LEFT)

            def __init__(self) -> None:
                super().__init__(0)
                self.calls = 0

            def choice(self, seq: Any) -> Any:
                self.calls += 1
                if self.calls <= Tome.PRIMER.scramble:  # the first walk: round and round
                    step = self.loop[(self.calls - 1) % len(self.loop)]
                    return next(item for item in seq if item[0] == step)
                return super().choice(seq)  # then a real walk

        puzzle = Puzzle(Tome.PRIMER, list(solved_board(3)))
        walker = RoundAndRound()
        puzzle.mix(walker)
        self.assertFalse(puzzle.solved)
        self.assertEqual(walker.calls, 2 * Tome.PRIMER.scramble, "the first walk was undone")
        self.assertEqual(puzzle.moves, 0)

    def test_the_parity_check_itself(self) -> None:
        self.assertTrue(solvable(list(solved_board(3)), 3))
        self.assertFalse(solvable([2, 1, 3, 4, 5, 6, 7, 8, GAP], 3))
        self.assertTrue(solvable(list(solved_board(4)), 4))
        self.assertFalse(solvable([2, 1, *range(3, 16), GAP], 4))


class RuleTests(unittest.TestCase):
    def test_tomes_and_wits(self) -> None:
        self.assertEqual([t.size for t in Tome], [3, 4, 5])
        self.assertEqual([t.blueprints for t in Tome], [1, 2, 4])
        self.assertEqual([t.wits for t in Tome], [1, 5, 10])
        self.assertIs(Tome.from_key("codex"), Tome.CODEX)
        self.assertIsNone(Tome.from_key("atlas"))
        self.assertEqual([daily_solves(level) for level in (1, 4, 8, 50)], [2, 3, 4, MOST_SOLVES])

    def test_solves_from_the_entries_and_the_daily_limit(self) -> None:
        library = build(
            [
                solve(1, "treatise", 80, uid="b"),
                solve(0, uid="a"),
                solve(2, "atlas"),  # a tome this version doesn't know
                solve(3, moves="lots"),  # moves that can't be read count as none
                Entry(GAME, "burn", at(4), {"tome": "primer"}),
                Entry("forge", SOLVE, at(5), {"tome": "primer"}),
            ]
        )
        self.assertEqual(
            [s.tome for s in library.solves], [Tome.PRIMER, Tome.TREATISE, Tome.PRIMER]
        )
        self.assertEqual([s.moves for s in library.solves], [30, 80, 0])
        self.assertEqual(library.blueprints_made, 1 + 2 + 1)
        today = at(0).astimezone().date()
        self.assertEqual(library.solved_on(today), 3)
        self.assertIsNone(why_not_keep(build([]), Tome.PRIMER, 1, today))
        self.assertIn("Wits level 5", why_not_keep(library, Tome.TREATISE, 4, today) or "")
        self.assertIn("practice", why_not_keep(library, Tome.PRIMER, 1, today) or "")


class UpgradeRuleTests(unittest.TestCase):
    def test_new_upgrades_need_blueprints(self) -> None:
        self.assertEqual([u.blueprints for u in Upgrade][:4], [0, 0, 0, 0], "old ones don't")
        sign = Upgrade.SIGN
        self.assertIn("3 blueprints", why_not_upgrade(sign, [], 999, 99, 2) or "")
        self.assertIn("fittings", why_not_upgrade(sign, [], 999, 0, 99) or "")
        self.assertIsNone(why_not_upgrade(sign, [], 150, 6, 3))
        self.assertIsNone(why_not_upgrade(Upgrade.BARRELS, [], 60, 4), "no blueprints needed")

    def test_the_taproom_counts_blueprints_spent(self) -> None:
        def entry(when: float, **data: object) -> Entry:
            return Entry(taproom.GAME, taproom.UPGRADE, at(when), dict(data))

        built = taproom.build(
            [
                entry(1, upgrade="sign", price=150, fittings=6, blueprints=3),
                entry(2, upgrade="barrels", price=60, fittings=4),  # an older device's row
                entry(3, upgrade="sign", price=150, fittings=6, blueprints=3),  # counted once
            ]
        )
        self.assertEqual((built.spent, built.fittings_spent, built.blueprints_spent), (210, 10, 3))


class ServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.now = START
        self.book = self.open("a.db")
        self.addCleanup(self.book.close)

    def open(self, name: str) -> Book:
        return Book(Database(Path(self._dir.name) / name), now=lambda: self.now)

    def earn(self, book: Book, tasks: int, skill: Skill = Skill.WITS) -> None:
        for _ in range(tasks):
            title = f"Study chapter {next(NUMBERS)} of the long book"
            task = book.tasks.add(title, Rarity.LEGENDARY, (skill,))
            book.tasks.log(task.id)

    def build_library(self, book: Book) -> None:
        self.earn(book, 5)
        book.taproom.buy(Room.LIBRARY)

    def solved(self, book: Book, tome: Tome = Tome.PRIMER) -> Puzzle:
        puzzle = book.library.new_puzzle(tome, random.Random(2))
        for index in range(len(puzzle.tiles)):  # put it in order by hand
            puzzle.tiles[index] = solved_board(tome.size)[index]
        puzzle.moves = 12
        return puzzle

    def test_the_library_needs_its_room(self) -> None:
        state = self.book.library.state()
        self.assertFalse(state.built)
        with self.assertRaisesRegex(UserError, NOT_BUILT):
            self.book.library.new_puzzle(Tome.PRIMER)
        with self.assertRaisesRegex(UserError, NOT_BUILT):
            self.book.library.keep(Puzzle(Tome.PRIMER, list(solved_board(3))))
        self.build_library(self.book)
        self.assertTrue(self.book.library.state().built)

    def test_wits_unlocks_the_tomes(self) -> None:
        self.build_library(self.book)
        wits = self.book.progress.skills()[Skill.WITS].level
        state = self.book.library.state()
        self.assertEqual(state.wits_level, wits)
        for tome_state in state.tomes:
            self.assertEqual(tome_state.reason is None, wits >= tome_state.tome.wits)
        self.assertIn("Wits level 10", state.tomes[2].reason or "")
        with self.assertRaisesRegex(UserError, "Wits level 10"):
            self.book.library.new_puzzle(Tome.CODEX)
        puzzle = self.book.library.new_puzzle(Tome.PRIMER, random.Random(1))
        self.assertEqual((puzzle.tome, puzzle.moves, puzzle.solved), (Tome.PRIMER, 0, False))

    def test_only_solved_puzzles_are_kept_up_to_the_daily_limit(self) -> None:
        self.build_library(self.book)
        topics: list[str] = []
        self.book.subscribe(topics.append)
        unsolved = self.book.library.new_puzzle(Tome.PRIMER, random.Random(3))
        with self.assertRaisesRegex(UserError, NOT_SOLVED):
            self.book.library.keep(unsolved)
        limit = self.book.library.state().daily_solves
        for _ in range(limit):
            self.assertEqual(self.book.library.keep(self.solved(self.book)), 1)
        self.assertEqual(topics, [TOPIC_TAPROOM] * limit)
        state = self.book.library.state()
        self.assertEqual((state.solved_today, state.blueprints), (limit, limit))
        self.assertTrue(state.practice)
        with self.assertRaisesRegex(UserError, "practice"):
            self.book.library.keep(self.solved(self.book))
        self.now += timedelta(days=1)
        self.assertFalse(self.book.library.state().practice, "a new day")
        self.book.library.keep(self.solved(self.book))
        self.assertEqual(self.book.taproom.state().blueprints, limit + 1)

    def test_blueprints_fittings_and_coin_buy_the_new_upgrades(self) -> None:
        for _ in range(40):  # enough Hearth for both the Library and the Forge
            if self.book.taproom.state().space >= 2:
                break
            self.earn(self.book, 1, Skill.HEARTH)
        self.build_library(self.book)
        self.earn(self.book, 8)
        self.book.taproom.buy(Room.FORGE)
        for _ in range(2):
            self.book.forge.keep(Metal.IRON, Quality.MASTERWORK)  # 6 fittings
        self.book.library.keep(self.solved(self.book))
        self.book.library.keep(self.solved(self.book))
        with self.assertRaisesRegex(UserError, "3 blueprints"):
            self.book.taproom.upgrade(Upgrade.SIGN)
        self.now += timedelta(days=1)
        self.book.library.keep(self.solved(self.book))
        before = self.book.taproom.state()
        self.assertIsNone(before.upgrades[list(Upgrade).index(Upgrade.SIGN)].reason)
        self.book.taproom.upgrade(Upgrade.SIGN)
        after = self.book.taproom.state()
        self.assertEqual((after.blueprints, after.fittings), (0, 0))
        self.assertEqual(after.coin, before.coin - Upgrade.SIGN.price)
        self.assertAlmostEqual(after.rate, before.rate + 2.0 * after.tier.multiplier)
        self.assertEqual(self.book.library.state().blueprints, 0)

    def test_the_library_syncs(self) -> None:
        phone = self.open("b.db")
        self.addCleanup(phone.close)
        self.build_library(self.book)
        self.book.library.keep(self.solved(self.book))
        phone.merge(self.book.changes_since())
        self.assertTrue(phone.library.state().built)
        phone.library.keep(self.solved(phone))
        self.book.merge(phone.changes_since())
        state = self.book.library.state()
        self.assertEqual((state.solved_today, state.blueprints), (2, 2))


if __name__ == "__main__":
    unittest.main()
