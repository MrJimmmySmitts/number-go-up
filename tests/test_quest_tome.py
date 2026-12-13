"""Tests for the Quest Tome and importing HTML guides straight onto the Quest Board."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.domain.errors import UserError
from numbergoup.domain.quest_file import QuestFileError
from numbergoup.domain.quest_guide import MAX_GUIDE_BYTES, read_guide
from numbergoup.quest_tome import from_tome, tome
from numbergoup.service.book import Book
from numbergoup.storage.database import Database
from numbergoup.wording.quest_board import plan_text

THURSDAY = date(2026, 12, 10)
GUIDE = """<!doctype html><html><head><title>Roadmap</title></head><body>
<h1>Ignored</h1>
<script type="text/x-quest+markdown" id="quest">
# Launch the coffee cart
## M0 Groundwork {cart}
- [ ] Checkpoint: Book a mentor
</script></body></html>"""


class TomeTests(unittest.TestCase):
    def test_every_quest_in_the_tome_reads_and_is_worth_adding(self) -> None:
        quests = tome()
        self.assertGreaterEqual(len(quests), 13, "with the six plans the Quest Forge had")
        self.assertEqual(len({q.key for q in quests}), len(quests), "keys are unique")
        self.assertEqual([q.plan.title for q in quests], sorted(q.plan.title for q in quests))
        for quest in quests:
            plan = quest.plan
            self.assertTrue(plan.summary, quest.key)
            self.assertGreaterEqual(plan.step_count, 10, quest.key)
            self.assertGreaterEqual(len(plan.stages), 3, quest.key)
            self.assertTrue(all(stage.name for stage in plan.stages), quest.key)
            self.assertFalse(any(s.done for st in plan.stages for s in st.steps), quest.key)
        self.assertIsNone(from_tome("no-such-quest"))
        self.assertEqual(plan_text(quests[0].plan).split()[-1], "milestones")
        self.assertFalse(
            any("checkpoint" in s.title.lower() for q in quests for st in q.plan.stages
                for s in st.steps),
            "every milestone is a checkpoint: no step needs to say so",
        )  # fmt: skip

    def test_adding_one_makes_a_quest_of_your_own_each_time(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            database = Database(Path(folder) / "book.db")
            try:
                board = Book(database, clock=lambda: THURSDAY).quest_board
                key = tome()[0].key
                first = board.add_from_tome(key)
                board.change_step(first.steps[0].id, "Changed")
                second = board.add_from_tome(key)
                self.assertNotEqual(first.quest.id, second.quest.id)
                self.assertNotEqual(second.steps[0].title, "Changed", "the tome is untouched")
                self.assertEqual(second.total, tome()[0].plan.step_count)
                for hostile in ("../../etc/passwd", "", "x" * 500, "'; DROP TABLE quests; --"):
                    with self.assertRaises(UserError):
                        board.add_from_tome(hostile)
            finally:
                database.close()


class GuideImportTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.folder = Path(self._dir.name)
        database = Database(self.folder / "book.db")
        self.addCleanup(database.close)
        self.board = Book(database, clock=lambda: THURSDAY).quest_board

    def test_an_html_guide_imports_its_quest_block(self) -> None:
        path = self.folder / "Roadmap.HTML"
        path.write_text(GUIDE, encoding="utf-8")
        state = self.board.import_file(path)
        self.assertEqual(state.quest.title, "Launch the coffee cart")
        self.assertEqual(state.steps[0].title, "Book a mentor", "its old checkpoint mark dropped")
        self.assertEqual(state.stages[0].track, "cart")

    def test_a_guide_without_a_block_is_read_from_its_headings(self) -> None:
        path = self.folder / "plain.htm"
        path.write_text(
            "<h1>Plant a garden</h1><p>Spring.</p><h2>Soil</h2><ul><li>Test it</li></ul>",
            encoding="utf-8",
        )
        state = self.board.import_file(path)
        self.assertEqual((state.quest.title, state.quest.summary), ("Plant a garden", "Spring."))
        self.assertEqual([s.title for s in state.steps], ["Test it"])

    def test_hostile_guides_are_refused_with_a_reason(self) -> None:
        for name, data in (
            ("empty.html", b""),
            ("binary.html", bytes(range(256)) * 4),
            ("no-steps.html", b"<h1>Title only</h1><script>alert(1)</script>"),
            ("bad-block.html", b'<script type="text/x-quest+markdown">not a quest</script>'),
        ):
            path = self.folder / name
            path.write_bytes(data)
            with self.assertRaises(QuestFileError, msg=name):
                self.board.import_file(path)
        with self.assertRaises(QuestFileError):
            read_guide(b" " * (MAX_GUIDE_BYTES + 1))
        big = self.folder / "big.html"
        with big.open("wb") as file:
            file.truncate(MAX_GUIDE_BYTES + 1)
        with self.assertRaises(QuestFileError):
            self.board.import_file(big)
        self.assertEqual(self.board.board(), [])


if __name__ == "__main__":
    unittest.main()
