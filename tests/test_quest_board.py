"""Tests for the Quest Board: quests and steps, their XP, importing, syncing.

Also that a profile from before the Quest Board (schema 13) still opens.
"""

from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
from checks import import_quest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.domain.errors import UserError
from numbergoup.domain.quest_board import (
    QUEST_BONUS,
    STAGE_BONUS,
    STEP_XP,
    Quest,
    QuestState,
    Step,
    finishing,
    group_steps,
    order_quests,
    quest_xp,
)
from numbergoup.domain.quest_file import MAX_FILE_BYTES, QuestFileError, read_quest_text
from numbergoup.domain.quest_stages import StageSetting
from numbergoup.service.book import Book
from numbergoup.service.hub import TOPIC_QUESTS, TOPIC_TASKS
from numbergoup.storage.database import Database
from numbergoup.storage.schema import SCHEMA_VERSION
from numbergoup.sync.changes import Change
from numbergoup.sync.handshake import PROTOCOL_VERSION

THURSDAY = date(2026, 12, 10)
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "schema_v13.sql"
CART = """\
# Launch the coffee cart
From a plan to the first weekend.

## Advice
- [ ] Book a mentor session
  45 minutes, free.
- [ ] Call the council

## Money
- [ ] Order the credit reports
"""


def step(step_id: int, stage: str, position: float, done: date | None = None) -> Step:
    return Step(step_id, stage, position, f"step {step_id}", "", done)


class QuestRulesTests(unittest.TestCase):
    def test_steps_group_into_stages_in_order_of_their_first_step(self) -> None:
        stages = group_steps([step(3, "B", 3), step(1, "A", 1), step(2, "B", 2), step(4, "A", 4)])
        self.assertEqual([(s.name, [x.id for x in s.steps]) for s in stages],
                         [("A", [1, 4]), ("B", [2, 3])])  # fmt: skip

    def test_the_current_stage_is_the_first_with_a_step_to_do(self) -> None:
        quest = Quest(0, "q", "q", "")
        steps = [step(1, "A", 1, THURSDAY), step(2, "B", 2), step(3, "C", 3)]
        current = QuestState(quest, group_steps(steps)).current_stage
        self.assertEqual(current.name if current else None, "B")
        done = [step(1, "A", 1, THURSDAY), step(2, "B", 2, THURSDAY)]
        self.assertIsNone(QuestState(quest, group_steps(done)).current_stage, "finished")
        self.assertIsNone(QuestState(quest, ()).current_stage, "no steps yet")

    def test_xp_for_steps_finished_stages_and_the_whole_quest(self) -> None:
        stages = group_steps([step(1, "A", 1, THURSDAY), step(2, "B", 2)])
        self.assertEqual(quest_xp(stages), STEP_XP + STAGE_BONUS)
        stages = group_steps([step(1, "A", 1, THURSDAY), step(2, "B", 2, THURSDAY)])
        self.assertEqual(quest_xp(stages), 2 * STEP_XP + 2 * STAGE_BONUS + QUEST_BONUS)
        self.assertEqual(quest_xp(()), 0, "an empty quest earns nothing")

    def test_quests_under_way_come_first_and_finished_last(self) -> None:
        def state(name: str, *done: bool) -> QuestState:
            steps = [step(i, "", i, THURSDAY if d else None) for i, d in enumerate(done, 1)]
            return QuestState(Quest(0, name, name, ""), group_steps(steps))

        board = order_quests([
            state("done", True), state("new", False),
            state("half", True, False), state("most", True, True, False),
        ])  # fmt: skip
        self.assertEqual([s.quest.title for s in board], ["most", "half", "new", "done"])

    def test_what_ticking_a_step_finishes(self) -> None:
        steps = [step(1, "A", 1, THURSDAY), step(2, "A", 2), step(3, "B", 3), step(4, "B", 4)]
        state = QuestState(Quest(0, "q", "q", ""), group_steps(steps))
        self.assertEqual(finishing(state, 2), "stage")
        self.assertIsNone(finishing(state, 3), "B has another step to do")
        last = [step(1, "A", 1, THURSDAY), step(2, "A", 2, THURSDAY), step(3, "B", 3)]
        state = QuestState(Quest(0, "q", "q", ""), group_steps(last))
        self.assertEqual(finishing(state, 3), "quest")
        self.assertIsNone(finishing(state, 99), "not one of its steps")


class QuestServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.folder = Path(self._dir.name)
        self.database = Database(self.folder / "book.db")
        self.addCleanup(self.database.close)
        self.book = Book(self.database, clock=lambda: THURSDAY)
        self.heard: list[str] = []
        self.book.subscribe(self.heard.append)
        self.board = self.book.quest_board

    def test_importing_a_quest_keeps_its_stages_steps_and_details(self) -> None:
        state = import_quest(self.board, CART)
        self.assertEqual(state.quest.title, "Launch the coffee cart")
        self.assertEqual(state.quest.summary, "From a plan to the first weekend.")
        self.assertEqual([s.name for s in state.stages], ["Advice", "Money"])
        self.assertEqual(state.steps[0].details, "45 minutes, free.")
        self.assertEqual((state.done, state.total), (0, 3))
        self.assertIn(TOPIC_QUESTS, self.heard)

    def test_ticking_steps_earns_xp_and_bonuses_and_untick_takes_it_back(self) -> None:
        state = import_quest(self.board, CART)
        before = self.book.progress.character().total
        first, second, third = (s.id for s in state.steps)
        self.assertEqual(self.board.tick(first).xp, STEP_XP)
        self.assertIn(TOPIC_TASKS, self.heard)
        self.assertEqual(self.board.tick(second).xp, STEP_XP + STAGE_BONUS)
        self.assertEqual(self.board.tick(third).xp, STEP_XP + STAGE_BONUS + QUEST_BONUS)
        whole = 3 * STEP_XP + 2 * STAGE_BONUS + QUEST_BONUS
        self.assertEqual(self.book.progress.character().total, before + whole)
        self.assertTrue(self.board.quest(state.quest.id).finished)
        with self.assertRaises(UserError):
            self.board.tick(first)
        self.board.untick(third)
        self.assertEqual(self.book.progress.character().total,
                         before + 2 * STEP_XP + STAGE_BONUS)  # fmt: skip
        self.assertEqual(self.board.quest(state.quest.id).steps[0].done, THURSDAY)

    def test_making_a_quest_by_hand(self) -> None:
        state = self.board.create("  Plan the  IT side ", "Contracts")
        self.assertEqual((state.quest.title, state.total), ("Plan the IT side", 0))
        quest_id = state.quest.id
        self.board.add_step(quest_id, "Register an ABN", stage="Setup")
        self.board.add_step(quest_id, "Write a rate card", "Hourly and fixed", stage="Sales")
        self.board.add_step(quest_id, "Get insurance", stage="Setup")
        state = self.board.quest(quest_id)
        self.assertEqual([(s.name, [x.title for x in s.steps]) for s in state.stages],
                         [("Setup", ["Register an ABN", "Get insurance"]),
                          ("Sales", ["Write a rate card"])])  # fmt: skip
        self.board.change_step(state.steps[0].id, "Register the ABN", "On abr.gov.au")
        self.board.change(quest_id, "IT plan", "")
        self.board.delete_step(state.steps[1].id)
        state = self.board.quest(quest_id)
        self.assertEqual(state.quest.title, "IT plan")
        self.assertEqual([(x.title, x.details) for x in state.steps],
                         [("Register the ABN", "On abr.gov.au"),
                          ("Write a rate card", "Hourly and fixed")])  # fmt: skip

    def test_bad_typing_is_refused(self) -> None:
        with self.assertRaises(UserError):
            self.board.create("   ")
        quest_id = self.board.create("Q").quest.id
        for bad in ("", "x" * 201):
            with self.assertRaises(UserError):
                self.board.add_step(quest_id, bad)
        with self.assertRaises(UserError):
            self.board.add_step(quest_id, "ok", stage="s" * 81)
        with self.assertRaises(UserError):
            self.board.add_step(quest_id + 99, "ok")

    def test_exporting_gives_a_file_that_imports_the_same(self) -> None:
        state = import_quest(self.board, CART)
        self.board.tick(state.steps[0].id)
        text = self.board.export_text(state.quest.id)
        self.assertIn("- [x] Book a mentor session", text)
        copy = import_quest(self.board, text)
        self.assertEqual([(s.title, s.details, s.done) for s in copy.steps],
                         [(s.title, s.details, s.done)
                          for s in self.board.quest(state.quest.id).steps])  # fmt: skip

    def test_deleting_a_quest_takes_its_steps_and_xp(self) -> None:
        state = import_quest(self.board, CART)
        before = self.book.progress.character().total
        self.board.tick(state.steps[0].id)
        self.board.delete(state.quest.id)
        self.assertEqual(self.board.board(), [])
        self.assertEqual(self.book.progress.character().total, before)

    def test_importing_files_and_refusing_bad_ones(self) -> None:
        good = self.folder / "cart.quest.md"
        good.write_text(CART, encoding="utf-8")
        self.assertEqual(self.board.import_file(good).total, 3)
        big = self.folder / "big.quest.md"
        big.write_bytes(b"# Q\n" + b"x" * MAX_FILE_BYTES)
        with self.assertRaises(QuestFileError):
            self.board.import_file(big)
        with self.assertRaises(QuestFileError):
            self.board.import_file(self.folder / "missing.quest.md")
        self.assertEqual(len(self.board.board()), 1, "nothing was added by the bad files")

    def test_sql_in_a_quest_is_only_text(self) -> None:
        title = "Q'); DROP TABLE quests; --"
        import_quest(self.board, f"# {title}\n- [ ] x'; DELETE FROM quest_steps; --\n")
        (state,) = self.board.board()
        self.assertEqual((state.quest.title, state.total), (title, 1))


class QuestSyncTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        books = []
        for name in ("computer", "phone"):
            database = Database(Path(self._dir.name) / f"{name}.db")
            self.addCleanup(database.close)
            books.append(Book(database, clock=lambda: THURSDAY))
        self.computer, self.phone = books

    def sync(self) -> None:
        self.phone.merge(self.computer.changes_since())
        self.computer.merge(self.phone.changes_since())

    def test_quests_and_their_steps_travel_both_ways(self) -> None:
        self.assertGreaterEqual(PROTOCOL_VERSION, 7, "quests need the newer protocol")
        made = import_quest(self.computer.quest_board, CART)
        self.sync()
        (copy,) = self.phone.quest_board.board()
        self.assertEqual([s.title for s in copy.steps], [s.title for s in made.steps])
        self.phone.quest_board.tick(copy.steps[0].id)
        self.phone.quest_board.add_step(copy.quest.id, "Buy the cart", stage="Money")
        self.sync()
        state = self.computer.quest_board.quest(made.quest.id)
        self.assertEqual((state.done, state.total), (1, 4))
        self.assertEqual(
            self.computer.progress.character().total, self.phone.progress.character().total
        )
        self.computer.quest_board.delete(made.quest.id)
        self.sync()
        self.assertEqual(self.phone.quest_board.board(), [])

    def quest(self, **data: object) -> Change:
        good: dict[str, object] = {
            "title": "Launch", "summary": "", "stages": "{}",
            "created_at": "2026-12-10T08:00:00", "updated_at": "2026-12-10T08:00:00",
        }  # fmt: skip
        good.update(data)
        return Change("quest", "q" * 32, "1800000000000-0000-00000000000000ff", good)

    def step(self, **data: object) -> Change:
        good: dict[str, object] = {
            "quest": "q" * 32, "stage": "", "position": 1.0, "title": "Do it",
            "details": "", "done": "", "gate": 0, "notes": "",
            "created_at": "2026-12-10T08:00:00", "updated_at": "2026-12-10T08:00:00",
        }  # fmt: skip
        good.update(data)
        return Change("quest_step", "s" * 32, "1800000000000-0000-00000000000000ff", good)

    def test_hostile_quests_and_steps_are_refused_and_the_rest_merge(self) -> None:
        hostile = [
            self.quest(title=""), self.quest(title="t" * 81), self.quest(title=["Launch"]),
            self.quest(title=b"\x00"), self.quest(summary="s" * 301), self.quest(summary=None),
            self.step(quest=""), self.step(quest="q" * 65), self.step(quest=None),
            self.step(stage="s" * 81), self.step(position="first"), self.step(title=""),
            self.step(title="t" * 201), self.step(details="d" * 1001),
            self.step(done="yesterday"), self.step(done="2026-13-01"),
            self.step(done="'; DROP TABLE quest_steps; --"), self.step(done={"day": 1}),
            self.quest(stages="s" * 20001), self.quest(stages=None), self.quest(stages=["x"]),
            self.step(gate=2), self.step(gate="yes"), self.step(gate=None),
            self.step(notes="n" * 2001), self.step(notes=None),
        ]  # fmt: skip
        for change in hostile:
            result = self.phone.merge([change])
            self.assertEqual((result.applied, result.rejected), (0, 1), change.data)
        self.assertEqual(self.phone.merge([self.quest(), self.step(done="2026-12-09")]).applied, 2)
        (state,) = self.phone.quest_board.board()
        self.assertEqual((state.quest.title, state.done), ("Launch", 1))

    def test_stage_settings_that_arent_right_are_left_out_not_trusted(self) -> None:
        texts = ("not json", "[1, 2]", '{"": 5}', '{"x": {"due": "bad", "track": "No Way!"}}',
                 '{"x": {"due": "2027-01-15", "track": "cart"}, "y": []}')  # fmt: skip
        for count, text in enumerate(texts):
            change = self.quest(stages=text)
            later = f"18000000000{count:02d}-0000-00000000000000ff"
            self.assertEqual(
                self.phone.merge([Change(change.kind, change.uid, later, change.data)]).applied, 1
            )
        self.phone.merge([self.step()])
        (state,) = self.phone.quest_board.board()
        self.assertEqual(
            dict(state.quest.settings), {"x": StageSetting(date(2027, 1, 15), "cart")}
        )

    def test_steps_whose_quest_is_gone_are_left_out(self) -> None:
        self.assertEqual(self.phone.merge([self.step(quest="z" * 32)]).applied, 1)
        self.assertEqual(self.phone.quest_board.board(), [])
        self.assertEqual(self.phone.progress.character().total, 0)


class SchemaThirteenTests(unittest.TestCase):
    """A profile saved before the Quest Board (schema 13) opens, keeps everything, gains it."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.path = Path(self._dir.name) / "book.db"
        connection = sqlite3.connect(self.path)
        connection.executescript(FIXTURE.read_text(encoding="utf-8"))
        connection.execute("PRAGMA user_version = 13")
        connection.commit()
        connection.close()

    def open(self) -> Book:
        database = Database(self.path)
        self.addCleanup(database.close)
        return Book(database, clock=lambda: THURSDAY)

    def test_it_opens_with_everything_kept(self) -> None:
        book = self.open()
        connection = sqlite3.connect(self.path)
        self.addCleanup(connection.close)
        self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], SCHEMA_VERSION)
        self.assertEqual([p.goal.name for p in book.goals.progress()], ["Coffee cart"])
        self.assertEqual([n.text for n in book.calendar.on(THURSDAY).notes], ["Call the council"])
        self.assertGreater(book.progress.character().total, 0)
        self.assertEqual(book.quest_board.board(), [])

    def test_it_gains_quests_that_sync(self) -> None:
        book = self.open()
        before = {change.uid for change in book.changes_since()}
        import_quest(book.quest_board, read_quest_title_only())
        new = [change for change in book.changes_since() if change.uid not in before]
        self.assertEqual(sorted(c.kind for c in new), ["quest", "quest_step"])


def read_quest_title_only() -> str:
    text = "# A quest\n- [ ] Its one step\n"
    read_quest_text(text)  # it is a quest file
    return text


if __name__ == "__main__":
    unittest.main()
