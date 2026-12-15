"""Tests for quest steps' locks: milestone steps, critical steps and critical milestones.

Steps are ticked in any order, but a milestone step waits for the rest of its
stage, a critical step for the steps above it, and a critical milestone holds back
the milestones after it on its track. Also the marks in quest files (and hostile
ones), a profile from before critical steps (schema 16), and an older device's
changes, which leave the new field out.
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
    LockKind,
    Quest,
    QuestState,
    Step,
    group_steps,
    lock,
)
from numbergoup.domain.quest_file import QuestFileError, read_quest_text, write_quest
from numbergoup.domain.quest_stages import StageSetting
from numbergoup.service.book import Book
from numbergoup.storage.database import Database
from numbergoup.storage.schema import SCHEMA_VERSION
from numbergoup.sync.changes import Change
from numbergoup.wording.quest_board import step_hints, step_title

MONDAY = date(2026, 12, 14)
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "schema_v16.sql"
GUIDE = """\
# Put the business online
## M0 Groundwork {critical, cart}
- [ ] Settle the name
- [ ] Critical: Register the business name
- [ ] Set up a password manager
- [ ] Checkpoint: Name cleared and registered

## M1 Domain {cart}
- [ ] Check which names are free
- [ ] Critical: Checkpoint: Domain registered

## IT1 Hosting {it}
- [ ] Pick a host
"""


def step(
    step_id: int,
    stage: str = "A",
    *,
    done: bool = False,
    milestone: bool = False,
    critical: bool = False,
) -> Step:
    day = MONDAY if done else None
    return Step(step_id, stage, float(step_id), f"step {step_id}", "", day, "", milestone,
                critical)  # fmt: skip


def state_of(*steps: Step, settings: dict[str, StageSetting] | None = None) -> QuestState:
    return QuestState(Quest(0, "q", "q", ""), group_steps(list(steps), settings))


class LockRulesTests(unittest.TestCase):
    def test_plain_steps_go_in_any_order(self) -> None:
        state = state_of(step(1), step(2), step(3, "B"))
        self.assertEqual([lock(state, n) for n in (1, 2, 3, 99)], [None] * 4)

    def test_a_milestone_step_waits_for_the_rest_of_its_stage(self) -> None:
        state = state_of(step(1), step(2, milestone=True), step(3), step(4, "B"))
        found = lock(state, 2)
        assert found is not None
        self.assertEqual(found.kind, LockKind.MILESTONE)
        self.assertEqual([s.id for s in found.waiting], [1, 3], "below it too, not stage B")
        self.assertIn("the other 2 steps", found.text)
        state = state_of(step(1, done=True), step(2, milestone=True), step(3, done=True))
        self.assertIsNone(lock(state, 2), "the rest are done")

    def test_two_milestone_steps_dont_wait_on_each_other(self) -> None:
        state = state_of(step(1, done=True), step(2, milestone=True), step(3, milestone=True))
        self.assertIsNone(lock(state, 2))
        found = lock(state, 3)
        assert found is not None
        self.assertEqual([s.id for s in found.waiting], [2])
        self.assertIn("“step 2” is done", found.text)

    def test_a_critical_step_waits_for_the_steps_above_it(self) -> None:
        state = state_of(step(1), step(2, done=True), step(3, critical=True), step(4))
        found = lock(state, 3)
        assert found is not None
        self.assertEqual((found.kind, [s.id for s in found.waiting]), (LockKind.CRITICAL, [1]))
        self.assertIn("after “step 1”", found.text)
        self.assertIsNone(lock(state, 4), "steps below it don't wait for it")
        first = state_of(step(1, critical=True), step(2))
        self.assertIsNone(lock(first, 1), "nothing above it")

    def test_a_critical_milestone_seals_the_ones_after_it(self) -> None:
        settings = {"A": StageSetting(critical=True)}
        state = state_of(step(1), step(2, "B"), settings=settings)
        found = lock(state, 2)
        assert found is not None
        self.assertEqual((found.kind, found.stage.name), (LockKind.SEALED, "A"))
        self.assertIn("critical milestone “A”", found.text)
        self.assertIsNone(lock(state, 1))

    def test_a_done_step_has_no_lock(self) -> None:
        state = state_of(step(1), step(2, done=True, critical=True))
        self.assertIsNone(lock(state, 2), "it can still be unticked")

    def test_the_next_step_is_one_that_can_be_ticked(self) -> None:
        state = state_of(step(1, milestone=True), step(2), step(3))
        self.assertEqual(state.next_step, state.steps[1])
        locked = state_of(step(1, critical=True), step(2, "B"), settings={"A": StageSetting()})
        self.assertEqual(locked.next_step, locked.steps[0])

    def test_marks_and_reasons_are_shown(self) -> None:
        state = state_of(step(1), step(2, milestone=True, critical=True))
        found = lock(state, 2)
        self.assertEqual(step_title(state.steps[1], found), "🔒 ‼ ◆ step 2")
        self.assertEqual(step_title(state.steps[0], None), "step 1")
        hints = step_hints(state.steps[1], found)
        self.assertEqual(len(hints), 3)
        assert found is not None
        self.assertEqual(hints[0], found.text)


class QuestFileMarkTests(unittest.TestCase):
    def test_marks_are_read_and_written_back(self) -> None:
        plan = read_quest_text(GUIDE)
        groundwork, domain, hosting = plan.stages
        self.assertEqual(groundwork.setting, StageSetting(None, "cart", critical=True))
        self.assertFalse(domain.setting.critical)
        self.assertEqual(
            [(s.title, s.milestone, s.critical) for s in groundwork.steps],
            [("Settle the name", False, False), ("Register the business name", False, True),
             ("Set up a password manager", False, False),
             ("Name cleared and registered", True, False)],
        )  # fmt: skip
        both = domain.steps[1]
        self.assertEqual((both.title, both.milestone, both.critical),
                         ("Domain registered", True, True))  # fmt: skip
        text = write_quest(plan)
        self.assertEqual(read_quest_text(text), plan)
        self.assertIn("## M0 Groundwork {critical, cart}", text)
        self.assertIn("- [ ] Critical: Checkpoint: Domain registered", text)
        self.assertEqual(hosting.setting, StageSetting(None, "it"))

    def test_marks_in_any_order_and_case(self) -> None:
        plan = read_quest_text(
            "# Q\n## A\n- [ ] milestone: critical: One\n- [ ] CRITICAL:Two\n- [ ] ! Three\n"
        )
        self.assertEqual(
            [(s.title, s.milestone, s.critical) for s in plan.stages[0].steps],
            [("One", True, True), ("Two", False, True), ("Three", True, False)],
        )

    def test_hostile_marks_stay_harmless(self) -> None:
        plan = read_quest_text(
            "# Q\n## A {critical, critical}\n- [ ] Critical:\n- [ ] Critical: Critical: x\n"
            "- [ ] Checkpoint: '); DROP TABLE quest_steps; --\n"
        )
        lone, twice, sql = plan.stages[0].steps
        self.assertEqual((lone.title, lone.critical), ("Critical:", False), "nothing after it")
        self.assertEqual((twice.title, twice.critical), ("Critical: x", True), "marked once")
        self.assertEqual(sql.title, "'); DROP TABLE quest_steps; --")
        for bad in ("# Q\n## A {critical, Bad Track!}\n- [ ] x\n",
                    "# Q\n- [ ] Critical: " + "x" * 201 + "\n"):  # fmt: skip
            with self.assertRaises(QuestFileError):
                read_quest_text(bad)

    def test_a_first_stage_with_no_name_is_never_critical(self) -> None:
        plan = read_quest_text("# Q\n- [ ] Loose\n## A {critical}\n- [ ] x\n")
        self.assertEqual(write_quest(plan), "# Q\n\n- [ ] Loose\n\n## A {critical}\n- [ ] x\n")


class ServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.database = Database(Path(self._dir.name) / "book.db")
        self.addCleanup(self.database.close)
        self.book = Book(self.database, clock=lambda: MONDAY)
        self.board = self.book.quest_board
        self.state = import_quest(self.board, GUIDE)

    def steps(self) -> list[Step]:
        return list(self.board.quest(self.state.quest.id).steps)

    def test_locked_steps_are_refused_with_the_reason(self) -> None:
        name, register, manager, cleared, free, domain, host = self.steps()
        self.assertGreater(self.board.tick(manager.id).xp, 0, "any order")
        self.board.tick(host.id)  # another track: open
        for locked, said in ((register.id, "Settle the name"), (cleared.id, "Locked"),
                             (free.id, "M0 Groundwork")):  # fmt: skip
            with self.assertRaises(UserError) as caught:
                self.board.tick(locked)
            self.assertIn(said, str(caught.exception))
        self.board.tick(name.id)
        self.board.tick(register.id)
        self.assertEqual(self.board.tick(cleared.id).quest_milestone, "stage")
        self.board.tick(free.id)
        self.assertEqual(self.board.tick(domain.id).quest_milestone, "quest")

    def test_marks_are_set_and_kept(self) -> None:
        first = self.steps()[0]
        self.board.set_marks(first.id, milestone=True, critical=True)
        again = self.steps()[0]
        self.assertEqual((again.milestone, again.critical), (True, True))
        self.board.change_step(first.id, "Settle the name, carefully")
        self.assertTrue(self.steps()[0].critical, "kept when its words change")
        quest = self.state.quest.id
        self.board.set_stage(quest, "M0 Groundwork", None, "cart", critical=False)
        self.assertFalse(self.board.quest(quest).stages[0].critical)
        self.assertEqual(read_quest_text(self.board.export_text(quest)).stages[0].steps[0].title,
                         "Settle the name, carefully")  # fmt: skip
        with self.assertRaises(UserError):
            self.board.set_marks(9999, milestone=True, critical=False)

    def test_an_older_devices_change_keeps_the_critical_mark(self) -> None:
        step = self.steps()[1]  # critical
        uid = self.database.connection.execute(
            "SELECT uid FROM quest_steps WHERE id = ?", (step.id,)
        ).fetchone()[0]
        (change,) = [c for c in self.book.changes_since() if c.uid == uid]
        older = dict(change.data, done=MONDAY.isoformat())
        del older["critical"]
        stamp = self.database.clock.next()
        result = self.book.merge([Change("quest_step", uid, stamp, older)])
        self.assertEqual((result.applied, result.rejected), (1, 0))
        merged = self.steps()[1]
        self.assertEqual((merged.done, merged.critical), (MONDAY, True))

    def test_hostile_critical_values_are_refused(self) -> None:
        step = self.steps()[0]
        uid = self.database.connection.execute(
            "SELECT uid FROM quest_steps WHERE id = ?", (step.id,)
        ).fetchone()[0]
        (change,) = [c for c in self.book.changes_since() if c.uid == uid]
        hostile = [2, "1; DROP TABLE quest_steps", None, [1]]
        stamps = [self.database.clock.next() for _ in hostile]
        changes = [
            Change("quest_step", uid, stamp, dict(change.data, critical=value))
            for stamp, value in zip(stamps, hostile, strict=True)
        ]
        result = self.book.merge(changes)
        self.assertEqual((result.applied, result.rejected), (0, len(hostile)))
        self.assertFalse(self.steps()[0].critical)
        missing = dict(change.data)
        del missing["gate"]  # not a field added since: still required
        result = self.book.merge([Change("quest_step", uid, self.database.clock.next(), missing)])
        self.assertEqual(result.rejected, 1)


class SchemaSixteenTests(unittest.TestCase):
    """A profile saved before critical steps (schema 16) opens and keeps everything."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.path = Path(self._dir.name) / "book.db"
        connection = sqlite3.connect(self.path)
        connection.executescript(FIXTURE.read_text(encoding="utf-8"))
        connection.commit()
        connection.close()

    def test_it_opens_its_checkpoints_milestone_steps_none_critical(self) -> None:
        database = Database(self.path)
        self.addCleanup(database.close)
        book = Book(database, clock=lambda: MONDAY)
        (state,) = book.quest_board.board()
        self.assertEqual(state.quest.title, "Launch the coffee cart")
        self.assertEqual(
            [(s.title, s.done, s.notes, s.milestone, s.critical) for s in state.steps],
            [("Book a mentor session", MONDAY, "Rang Monday.", False, False),
             ("Write your top 10 questions", None, "", True, False),
             ("Order the credit reports", None, "", False, False),
             ("Pick a borrowing limit", None, "", False, False)],
        )  # fmt: skip
        self.assertEqual(state.stages[0].track, "cart")
        self.assertFalse(state.stages[1].sealed, "no milestone is critical")
        self.assertIsNone(lock(state, state.steps[1].id), "the rest of M0 is done")
        book.quest_board.set_marks(state.steps[3].id, milestone=False, critical=True)
        self.assertTrue(book.quest_board.quest(state.quest.id).steps[3].critical)
        version = sqlite3.connect(self.path)
        self.addCleanup(version.close)
        self.assertEqual(version.execute("PRAGMA user_version").fetchone()[0], SCHEMA_VERSION)


class OlderDeviceTests(unittest.TestCase):
    """What a newer device sends an older one still reads: it ignores the new field."""

    def test_changes_carry_the_new_field(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            database = Database(Path(folder) / "book.db")
            try:
                book = Book(database, clock=lambda: MONDAY)
                import_quest(book.quest_board, GUIDE)
                steps = [c for c in book.changes_since() if c.kind == "quest_step"]
                self.assertEqual(sorted(c.data["critical"] for c in steps), [0] * 5 + [1] * 2)
                self.assertEqual(sum(c.data["gate"] for c in steps), 2)
            finally:
                database.close()


if __name__ == "__main__":
    unittest.main()
