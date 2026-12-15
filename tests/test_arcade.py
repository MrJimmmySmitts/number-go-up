"""Tests for the arcade's records (best scores, top 10s), kept in the ledger."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


from recordkit.ranking import Ranking

from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.games.arcade.scores import GAME, PLAYED, build
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.ledger import Entry
from numbergoup.service.book import Book
from numbergoup.service.hub import TOPIC_ARCADE
from numbergoup.storage.database import Database

START = datetime(2026, 12, 4, 8, 0, tzinfo=UTC)


class ScoreTests(unittest.TestCase):
    def test_best_scores_from_the_ledger(self) -> None:
        def played(
            hours: int, cabinet: str, score: object, variant: str = "", **more: object
        ) -> Entry:
            data = {"cabinet": cabinet, "score": score, "variant": variant, "seconds": 12, **more}
            return Entry(GAME, PLAYED, START + timedelta(hours=hours), data)

        scores = build(
            [
                played(2, "snake", 40),
                played(1, "snake", 25),
                played(3, "mines", 300, "hard", won=True, seconds=95.5),
                played(4, "mines", 90, "easy"),
                played(8, "mines", 71, "easy", won=True, seconds=40),
                played(9, "mines", 71, "easy", won=True, seconds=33),
                played(10, "mines", 71, "easy", won="yes", seconds=1),  # not a real win
                played(5, "garden", 99),  # a game that's gone
                played(6, "snake", -5),  # unreadable
                played(7, "snake", "lots"),
                Entry("taproom", PLAYED, START, {"cabinet": "snake", "score": 999}),
            ]
        )
        self.assertEqual(
            [p.score for p in scores.played], [25, 40, 300, 90, 71, 71, 71], "oldest first"
        )
        self.assertEqual(scores.best(Cabinet.SNAKE), 40)
        self.assertEqual(scores.fastest(Cabinet.MINES, "easy"), 33)
        self.assertEqual(scores.fastest(Cabinet.MINES), 33)
        self.assertEqual(scores.fastest(Cabinet.MINES, "hard"), 95.5)
        self.assertIsNone(scores.fastest(Cabinet.SNAKE))
        self.assertEqual(scores.wins(Cabinet.MINES), 3)
        self.assertEqual(scores.best(Cabinet.MINES), 300)
        self.assertEqual(scores.best(Cabinet.MINES, "easy"), 90)
        self.assertEqual(scores.best(Cabinet.PINBALL), 0)
        self.assertEqual((scores.plays(Cabinet.SNAKE), scores.plays(Cabinet.STORE)), (2, 0))
        self.assertTrue(Cabinet.MINES.timed)
        self.assertFalse(Cabinet.SNAKE.timed)
        self.assertEqual(scores.played[0].seconds, 12.0)
        easy = scores.board(Cabinet.MINES, "easy", Ranking.FASTEST)
        self.assertEqual([e.seconds for e in easy.entries], [33.0, 40.0], "wins, fastest first")
        self.assertEqual(easy.best.at if easy.best else None, START + timedelta(hours=9))
        snake = scores.board(Cabinet.SNAKE, "", Ranking.HIGHEST)
        self.assertEqual([e.score for e in snake.entries], [40, 25], "any game, best first")

    def test_a_board_keeps_the_top_ten(self) -> None:
        games = [
            Entry(GAME, PLAYED, START + timedelta(minutes=n), {"cabinet": "snake", "score": n})
            for n in range(1, 16)
        ]
        board = build(games).board(Cabinet.SNAKE, "", Ranking.HIGHEST)
        self.assertEqual([e.score for e in board.entries], list(range(15, 5, -1)))


class ArcadeServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.book = self.open("a.db")
        self.topics: list[str] = []
        self.book.subscribe(self.topics.append)

    def open(self, name: str) -> Book:
        book = Book(Database(Path(self._dir.name) / name), now=lambda: START)
        self.addCleanup(book.close)
        return book

    def test_every_game_gets_the_character_level(self) -> None:
        self.assertEqual(self.book.arcade.level(), 1)
        for title in ("Clean the oven", "Swim across the bay", "Call grandma"):
            task = self.book.tasks.add(title, Rarity.LEGENDARY, [Skill.DEXTERITY])
            self.book.tasks.log(task.id)
        level = self.book.progress.character().level
        self.assertGreater(level, 1)
        self.assertEqual(self.book.arcade.level(), level, "whatever the tasks' old stats")

    def test_finishing_games_keeps_the_best(self) -> None:
        first = self.book.arcade.finish(Cabinet.SNAKE, 30, seconds=41.27)
        self.assertEqual((first.score, first.best_before, first.new_best), (30, 0, True))
        worse = self.book.arcade.finish(Cabinet.SNAKE, 12)
        self.assertFalse(worse.new_best)
        self.assertEqual(self.book.arcade.best(Cabinet.SNAKE), 30)
        self.assertFalse(self.book.arcade.finish(Cabinet.MINES, 0).new_best, "nothing to beat")
        self.assertEqual(self.topics, [TOPIC_ARCADE] * 3)
        best = next(p for p in self.book.arcade.scores().played if p.score == 30)
        self.assertEqual(best.seconds, 41.3)

    def test_against_the_clock_the_record_is_the_fastest_win(self) -> None:
        lost = self.book.arcade.finish(Cabinet.MINES, 50, "beginner", 10.0)
        self.assertFalse(lost.new_best, "a loss is never a record, however quick")
        first = self.book.arcade.finish(Cabinet.MINES, 71, "beginner", 80.0, won=True)
        self.assertTrue(first.new_best)
        slower = self.book.arcade.finish(Cabinet.MINES, 71, "beginner", 95.0, won=True)
        self.assertFalse(slower.new_best)
        self.assertEqual(slower.fastest_before, 80.0)
        faster = self.book.arcade.finish(Cabinet.MINES, 71, "beginner", 61.04, won=True)
        self.assertTrue(faster.new_best)
        self.assertEqual(self.book.arcade.fastest(Cabinet.MINES, "beginner"), 61.0)
        self.assertIsNone(self.book.arcade.fastest(Cabinet.MINES, "expert"))
        other = self.book.arcade.finish(Cabinet.MINES, 381, "expert", 300.0, won=True)
        self.assertTrue(other.new_best, "each difficulty has its own record")

    def test_scores_sync(self) -> None:
        self.book.arcade.finish(Cabinet.BRICKS, 1200, "level 1")
        phone = self.open("b.db")
        phone.merge(self.book.changes_since())
        self.assertEqual(phone.arcade.best(Cabinet.BRICKS, "level 1"), 1200)


if __name__ == "__main__":
    unittest.main()
