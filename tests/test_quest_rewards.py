"""Tests for what finishing a quest's stages and the quest itself brings.

A chapter's and a quest's celebration, the prize box (once per quest, however
often it's finished), and the trophies.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
from checks import import_quest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.domain.progress import Outcome
from numbergoup.games.prizes.catalogue import has_prizes
from numbergoup.service.book import Book
from numbergoup.service.prizes import PRIZED, quest_cabinet
from numbergoup.storage.database import Database
from numbergoup.wording.quest_board import milestone_text, next_text, told, trophies_text

THURSDAY = date(2026, 12, 10)
CART = "# Launch the cart\n## Advice\n- [ ] Book a mentor\n## Money\n- [ ] Order reports\n"


class QuestRewardTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        database = Database(Path(self._dir.name) / "book.db")
        self.addCleanup(database.close)
        self.book = Book(database, clock=lambda: THURSDAY)
        self.board = self.book.quest_board
        self.state = import_quest(self.board, CART)

    def test_a_chapter_then_the_quest_with_its_box(self) -> None:
        first, last = self.state.steps
        chapter = self.board.tick(first.id)
        self.assertEqual((chapter.quest_milestone, chapter.milestone_name), ("stage", "Advice"))
        self.assertTrue(chapter.celebrated)
        self.assertEqual(chapter.prize_box, "")
        self.assertEqual(
            told("Book a mentor", chapter),
            f"Book a mentor: +{chapter.xp} XP. Milestone reached: Advice. "
            "Its bonus XP is yours, and the next is open.",
        )
        done = self.board.tick(last.id)
        cabinet = quest_cabinet(self.state.quest.uid)
        self.assertEqual((done.quest_milestone, done.milestone_name), ("quest", "Launch the cart"))
        self.assertEqual(done.prize_box, cabinet.label)
        self.assertIn(f"and a prize box for {cabinet.label}", milestone_text(done))
        self.assertEqual(self.book.prizes.collection().boxes_for(cabinet), 1)

    def test_finishing_a_quest_again_earns_no_second_box(self) -> None:
        first, last = self.state.steps
        self.board.tick(first.id)
        self.board.tick(last.id)
        self.board.untick(last.id)
        again = self.board.tick(last.id)
        self.assertEqual(again.prize_box, "")
        cabinet = quest_cabinet(self.state.quest.uid)
        self.assertEqual(self.book.prizes.collection().boxes_for(cabinet), 1)

    def test_every_device_picks_the_same_game_and_it_has_prizes(self) -> None:
        self.assertTrue(PRIZED)
        self.assertTrue(all(has_prizes(cabinet) for cabinet in PRIZED))
        self.assertEqual(quest_cabinet("a" * 32), quest_cabinet("a" * 32))
        self.assertEqual({quest_cabinet(f"{n:032x}") for n in range(40)}, set(PRIZED))

    def test_trophies(self) -> None:
        self.assertEqual(trophies_text([self.state]), "big jobs, step by step")
        for step in self.state.steps:
            self.board.tick(step.id)
        finished = self.board.quest(self.state.quest.id)
        self.assertEqual(finished.finished_on, THURSDAY)
        self.assertEqual(next_text(finished), "🏆 Finished 10 Dec 2026")
        self.assertEqual(trophies_text([finished]), "🏆 1 quest finished")
        self.assertEqual(trophies_text([finished, finished]), "🏆 2 quests finished")

    def test_nothing_finished_says_nothing_more(self) -> None:
        plain = Outcome(15, 0, 0, None, [])
        self.assertEqual(milestone_text(plain), "")
        self.assertEqual(told("Step", plain), "Step: +15 XP")


if __name__ == "__main__":
    unittest.main()
