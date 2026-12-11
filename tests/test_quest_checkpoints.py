"""Tests for quest checkpoints, step notes and stage settings (day and track).

Also that a profile from before them (schema 15) opens, keeps everything, and turns
its "Checkpoint: ..." steps into checkpoints.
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
    GATE_BONUS,
    QUEST_BONUS,
    QUEST_XP_PER_STEP,
    STAGE_BONUS,
    STEP_XP,
    Quest,
    QuestState,
    Step,
    group_steps,
    quest_bonus,
    quest_xp,
    sealing,
)
from numbergoup.domain.quest_file import QuestFileError, plan_of, read_quest_text, write_quest
from numbergoup.domain.quest_stages import (
    MAX_STAGES_TEXT,
    StageSetting,
    clean_track,
    read_settings,
    write_settings,
)
from numbergoup.service.book import Book
from numbergoup.sound.effects import reward_sound
from numbergoup.storage.database import Database
from numbergoup.storage.schema import SCHEMA_VERSION
from numbergoup.wording.quest_board import linked, stage_text, step_xp

THURSDAY = date(2026, 12, 10)
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "schema_v15.sql"
GUIDE = """\
# Cart and IT launch
Two tracks.

## M0 Groundwork {cart, due 2027-01-15}
- [ ] Book a mentor session
  Free. https://business.vic.gov.au/mentor.
  > Rang Monday: call back Thursday.
- [x] Checkpoint: Write your top 10 questions

## M1 Credit {cart}
- [ ] Order the credit reports
- [ ] ! Pick a borrowing limit

## IT1 Offer {it, due 2027-03-01}
- [ ] Write three offers
"""


def step(step_id: int, stage: str, *, done: date | None = None, gate: bool = False) -> Step:
    return Step(step_id, stage, float(step_id), f"step {step_id}", "", done, gate)


def state_of(*steps: Step) -> QuestState:
    return QuestState(Quest(0, "q", "q", ""), group_steps(list(steps)))


class CheckpointRulesTests(unittest.TestCase):
    def test_a_checkpoint_seals_every_later_stage_until_its_done(self) -> None:
        state = state_of(step(1, "A"), step(2, "A", gate=True), step(3, "B"), step(4, "C"))
        self.assertEqual([s.sealed for s in state.stages], [False, True, True])
        self.assertIsNone(sealing(state, 1), "its own stage is open")
        self.assertEqual(sealing(state, 3), state.steps[1])
        self.assertIsNone(sealing(state, 99), "a step that isn't there")
        opened = state_of(step(1, "A"), step(2, "A", gate=True, done=THURSDAY), step(3, "B"))
        self.assertEqual([s.sealed for s in opened.stages], [False, False])

    def test_checkpoints_pay_more_and_a_long_quest_pays_more_at_the_end(self) -> None:
        stages = group_steps([step(1, "A", done=THURSDAY, gate=True)])
        self.assertEqual(quest_xp(stages), STEP_XP + GATE_BONUS + STAGE_BONUS + QUEST_BONUS)
        self.assertEqual(quest_bonus(3), QUEST_BONUS, "a short quest still gets the bonus")
        self.assertEqual(quest_bonus(100), 100 * QUEST_XP_PER_STEP)
        self.assertEqual(step_xp(step(1, "A", gate=True)), STEP_XP + GATE_BONUS)

    def test_stage_headings_show_their_settings_and_seal(self) -> None:
        stages = group_steps(
            [step(1, "A", gate=True), step(2, "B")],
            {"B": StageSetting(date(2027, 2, 1), "cart")},
        )
        self.assertEqual(stage_text(stages[1]), "🔒 B · 0 / 1 · cart · by 1 Feb 2027")
        self.assertEqual(stage_text(stages[0]), "A · 0 / 1")

    def test_web_addresses_in_details_are_found(self) -> None:
        self.assertEqual(
            linked("See https://x.org/a?b=1. Or http://y.au"),
            [("See ", None), ("https://x.org/a?b=1", "https://x.org/a?b=1"), (". Or ", None),
             ("http://y.au", "http://y.au")],
        )  # fmt: skip
        self.assertEqual(
            linked("no links, just https:// alone"), [("no links, just https:// alone", None)]
        )


class StageSettingTests(unittest.TestCase):
    def test_tracks_are_short_words(self) -> None:
        self.assertEqual(clean_track("  Cart  "), "cart")
        self.assertEqual(clean_track("side hustle"), "side-hustle")
        self.assertEqual(clean_track(""), "")
        for bad in ("cart!", "x" * 21, "-lead", "<script>"):
            with self.assertRaises(UserError):
                clean_track(bad)

    def test_settings_round_trip_and_empty_ones_are_left_out(self) -> None:
        settings = {"A": StageSetting(date(2027, 1, 1), "cart"), "B": StageSetting()}
        self.assertEqual(read_settings(write_settings(settings)), {"A": settings["A"]})
        self.assertEqual(write_settings({}), "{}")

    def test_hostile_settings_are_left_out(self) -> None:
        for text in (None, 5, "", "{", "[]", '"x"', "x" * (MAX_STAGES_TEXT + 1),
                     '{"A": {"due": 20270101}}', '{"A": {"track": "<b>bold</b>"}}'):  # fmt: skip
            self.assertEqual(read_settings(text), {}, text)
        with self.assertRaises(UserError):
            write_settings({f"stage {n}" * 8: StageSetting(track="t") for n in range(400)})


class QuestFileTests(unittest.TestCase):
    def test_checkpoints_notes_and_stage_settings_are_read(self) -> None:
        plan = read_quest_text(GUIDE)
        groundwork, credit, offer = plan.stages
        self.assertEqual(groundwork.setting, StageSetting(date(2027, 1, 15), "cart"))
        self.assertEqual((credit.setting.track, offer.setting.track), ("cart", "it"))
        mentor, questions = groundwork.steps
        self.assertEqual(mentor.notes, "Rang Monday: call back Thursday.")
        self.assertEqual(mentor.details, "Free. https://business.vic.gov.au/mentor.")
        self.assertEqual((questions.title, questions.gate, questions.done),
                         ("Write your top 10 questions", True, True))  # fmt: skip
        self.assertEqual(
            (credit.steps[1].title, credit.steps[1].gate), ("Pick a borrowing limit", True)
        )

    def test_what_is_written_reads_back_the_same(self) -> None:
        plan = read_quest_text(GUIDE)
        again = read_quest_text(write_quest(plan))
        self.assertEqual(again, plan)
        self.assertIn("## M0 Groundwork {cart, due 2027-01-15}", write_quest(plan))
        self.assertIn("- [x] Checkpoint: Write your top 10 questions", write_quest(plan))

    def test_bad_stage_settings_are_refused_with_the_line(self) -> None:
        for heading in ("## A {due 2027-13-40}", "## A {Not A Track!}"):
            with self.assertRaises(QuestFileError) as caught:
                read_quest_text(f"# Q\n{heading}\n- [ ] x\n")
            self.assertIn("Line 2", str(caught.exception))
        with self.assertRaises(QuestFileError):
            read_quest_text("# Q\n- [ ] x\n  > " + "n" * 2001 + "\n")


class ServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        database = Database(Path(self._dir.name) / "book.db")
        self.addCleanup(database.close)
        self.book = Book(database, clock=lambda: THURSDAY)
        self.board = self.book.quest_board
        self.state = import_quest(self.board, GUIDE)

    def steps(self) -> list[Step]:
        return list(self.board.quest(self.state.quest.id).steps)

    def test_a_sealed_step_cant_be_ticked_until_the_checkpoint_is(self) -> None:
        quest = self.state.quest.id
        reports, limit, offers = self.steps()[2], self.steps()[3], self.steps()[4]
        self.assertEqual(self.board.tick(reports.id).quest_milestone, None)
        with self.assertRaises(UserError) as caught:
            self.board.tick(offers.id)
        self.assertIn("Pick a borrowing limit", str(caught.exception))
        self.assertEqual(self.board.tick(limit.id).quest_milestone, "stage")
        self.assertEqual(self.board.tick(self.steps()[0].id).quest_milestone, "stage")
        outcome = self.board.tick(offers.id)
        self.assertEqual(outcome.quest_milestone, "quest")
        self.assertEqual(reward_sound(outcome, 0), "quest_done")
        self.assertTrue(self.board.quest(quest).finished)

    def test_clearing_a_checkpoint_mid_stage_is_noticed(self) -> None:
        made = self.board.create("Q")
        self.board.add_step(made.quest.id, "Gate", stage="A", gate=True)
        self.board.add_step(made.quest.id, "After", stage="A")
        gate = self.board.quest(made.quest.id).steps[0]
        outcome = self.board.tick(gate.id)
        self.assertEqual(outcome.quest_milestone, "checkpoint")
        self.assertEqual(outcome.xp, STEP_XP + GATE_BONUS)
        self.assertEqual(reward_sound(outcome, 0), "chapter")

    def test_notes_gates_and_stage_settings_are_kept(self) -> None:
        first = self.steps()[0]
        self.board.set_notes(first.id, "  Spoke to Sam.\nQuote: $40  ")
        self.board.change_step(first.id, first.title, first.details, gate=True)
        self.board.set_stage(self.state.quest.id, "IT1 Offer", date(2027, 4, 1), "IT")
        state = self.board.quest(self.state.quest.id)
        self.assertEqual(
            (state.steps[0].notes, state.steps[0].gate), ("Spoke to Sam.\nQuote: $40", True)
        )
        self.assertEqual(state.stages[2].due, date(2027, 4, 1))
        self.assertEqual(state.stages[2].track, "it")
        self.board.change_step(first.id, "Renamed")  # gate left as it was
        self.assertTrue(self.board.quest(self.state.quest.id).steps[0].gate)
        with self.assertRaises(UserError):
            self.board.set_stage(self.state.quest.id, "No such stage", None)
        with self.assertRaises(UserError):
            self.board.set_stage(self.state.quest.id, "IT1 Offer", None, "Bad Track!")
        with self.assertRaises(UserError):
            self.board.set_notes(first.id, "n" * 2001)

    def test_export_keeps_checkpoints_notes_and_settings(self) -> None:
        self.board.set_notes(self.steps()[0].id, "Mine")
        text = self.board.export_text(self.state.quest.id)
        self.assertEqual(read_quest_text(text), plan_of(self.board.quest(self.state.quest.id)))
        self.assertIn("  > Mine", text)


class SchemaFifteenTests(unittest.TestCase):
    """A profile saved before checkpoints (schema 15) opens, keeps everything, gains them."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.path = Path(self._dir.name) / "book.db"
        connection = sqlite3.connect(self.path)
        connection.executescript(FIXTURE.read_text(encoding="utf-8"))
        connection.commit()
        connection.close()

    def test_it_opens_keeps_its_quest_and_marks_its_checkpoints(self) -> None:
        database = Database(self.path)
        self.addCleanup(database.close)
        book = Book(database, clock=lambda: THURSDAY)
        (state,) = book.quest_board.board()
        self.assertEqual(state.quest.title, "Launch the coffee cart")
        self.assertEqual([s.title for s in state.steps],
                         ["Book a mentor session", "Write your top 10 questions",
                          "Shortlist three trailers"])  # fmt: skip
        self.assertEqual([s.gate for s in state.steps], [False, True, False])
        self.assertEqual(state.steps[0].done, date(2026, 12, 11), "ticks kept")
        self.assertTrue(state.stages[1].sealed)
        self.assertEqual(dict(state.quest.settings), {})
        version = sqlite3.connect(self.path)
        self.addCleanup(version.close)
        self.assertEqual(version.execute("PRAGMA user_version").fetchone()[0], SCHEMA_VERSION)
        stamps = book.changes_since()
        self.assertTrue(any(c.kind == "quest_step" and c.data["gate"] == 1 for c in stamps),
                        "the marked checkpoint syncs")  # fmt: skip


if __name__ == "__main__":
    unittest.main()
