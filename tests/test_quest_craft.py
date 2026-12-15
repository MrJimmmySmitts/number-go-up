"""Tests for Quest Craft: drafting a quest by hand, and reshaping one on the board."""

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

from numbergoup.domain.errors import UserError
from numbergoup.domain.quest_board import MAX_STEPS, STAGE_BONUS, STEP_XP
from numbergoup.domain.quest_craft import (
    Draft,
    DraftMilestone,
    DraftStep,
    checked,
    draft_of,
    losing,
    new_draft,
    plan_of_draft,
)
from numbergoup.domain.quest_stages import StageSetting
from numbergoup.service.book import Book
from numbergoup.storage.database import Database

THURSDAY = date(2026, 12, 10)
CART = """\
# Launch the cart
## Groundwork {cart, due 2027-01-15}
- [x] Book a mentor
  Free, 45 minutes.
- [ ] Write questions
## Credit
- [ ] Order the reports
"""


def milestone(name: str, *titles: str, due: date | None = None) -> DraftMilestone:
    return DraftMilestone(name, [DraftStep(title) for title in titles], due)


class DraftTests(unittest.TestCase):
    def test_a_fresh_draft_has_a_milestone_ready_to_fill(self) -> None:
        draft = new_draft()
        self.assertEqual(len(draft.milestones), 1)
        self.assertEqual([step.title for step in draft.milestones[0].steps], [""])

    def test_a_draft_is_tidied_and_blank_steps_left_out(self) -> None:
        draft = Draft(
            "  Open a  bakery stall ",
            "",
            [milestone(" Plan  it ", "Find a market", "  ", ""), milestone("Open", "Bake")],
        )
        tidy = checked(draft)
        self.assertEqual(tidy.goal, "Open a bakery stall")
        self.assertEqual([m.name for m in tidy.milestones], ["Plan it", "Open"])
        self.assertEqual([s.title for s in tidy.milestones[0].steps], ["Find a market"])

    def test_a_goal_with_no_milestones_is_a_quest_to_fill_in_later(self) -> None:
        plan = plan_of_draft(checked(Draft("Someday")))
        self.assertEqual((plan.title, plan.stages), ("Someday", []))

    def test_what_cant_be_a_quest_is_refused_saying_why(self) -> None:
        cases = {
            "goal is": Draft("  ", milestones=[milestone("A", "x")]),
            "milestone 2 a name": Draft("G", milestones=[milestone("A", "x"), milestone("", "y")]),
            "Two milestones": Draft("G", milestones=[milestone("A", "x"), milestone("a", "y")]),
            "“A” a step": Draft("G", milestones=[milestone("A", "", " ")]),
            "too long": Draft("G", milestones=[milestone("A" * 81, "x")]),
            f"at most {MAX_STEPS}": Draft(
                "G", milestones=[milestone("A", *(f"s{n}" for n in range(MAX_STEPS + 1)))]
            ),
        }
        for words, draft in cases.items():
            with self.assertRaises(UserError, msg=words) as caught:
                checked(draft)
            self.assertIn(words, str(caught.exception))

    def test_a_plan_keeps_each_milestones_day(self) -> None:
        day = date(2027, 2, 1)
        plan = plan_of_draft(checked(Draft("G", milestones=[milestone("A", "x", due=day)])))
        self.assertEqual(plan.stages[0].setting, StageSetting(day))
        self.assertEqual(plan.step_count, 1)


class CraftServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        database = Database(Path(self._dir.name) / "book.db")
        self.addCleanup(database.close)
        self.book = Book(database, clock=lambda: THURSDAY)
        self.board = self.book.quest_board

    def test_crafting_adds_the_quest_with_its_milestones(self) -> None:
        state = self.board.craft(
            Draft("Bakery", "A stall", [milestone("Plan", "Find a market", due=THURSDAY),
                                        milestone("Open", "Bake", "Sell")])
        )  # fmt: skip
        quest = state.quest
        self.assertEqual((quest.title, quest.summary, state.total), ("Bakery", "A stall", 3))
        self.assertEqual([s.name for s in state.stages], ["Plan", "Open"])
        self.assertEqual(state.stages[0].due, THURSDAY)
        self.assertFalse(state.stages[1].sealed, "no milestone is critical yet")
        with self.assertRaises(UserError):
            self.board.craft(Draft(""))

    def test_a_quest_on_the_board_becomes_a_draft_and_back(self) -> None:
        state = import_quest(self.board, CART)
        draft = draft_of(state)
        self.assertEqual([m.name for m in draft.milestones], ["Groundwork", "Credit"])
        self.assertEqual(draft.milestones[0].track, "cart")
        self.assertEqual([s.done for s in draft.milestones[0].steps], [True, False])
        same = self.board.recraft(state.quest.id, draft)
        self.assertEqual(same, self.board.quest(state.quest.id))
        self.assertEqual(same.steps, state.steps, "nothing changed")
        self.assertEqual(same.quest.settings, state.quest.settings)

    def test_reshaping_keeps_whats_ticked_and_moves_steps(self) -> None:
        state = import_quest(self.board, CART)
        mentor = state.steps[0]
        self.board.set_notes(mentor.id, "Rang Monday")
        draft = draft_of(state)
        draft.goal = "Launch the coffee cart"
        draft.milestones[0].name = "M0 Groundwork"  # renamed: its day and track go with it
        draft.milestones[0].steps.append(DraftStep("Pick a mentor"))
        draft.milestones.insert(0, milestone("Decide", "Say yes"))
        draft.milestones[0].critical = True
        draft.milestones[2].steps.insert(0, draft.milestones[1].steps.pop(1))  # questions move
        after = self.board.recraft(state.quest.id, draft)
        self.assertEqual(after.quest.title, "Launch the coffee cart")
        self.assertEqual(
            [(s.name, [step.title for step in s.steps]) for s in after.stages],
            [("Decide", ["Say yes"]), ("M0 Groundwork", ["Book a mentor", "Pick a mentor"]),
             ("Credit", ["Write questions", "Order the reports"])],
        )  # fmt: skip
        kept = after.stages[1].steps[0]
        self.assertEqual((kept.id, kept.done, kept.details, kept.notes),
                         (mentor.id, THURSDAY, "Free, 45 minutes.", "Rang Monday"))  # fmt: skip
        self.assertEqual((after.stages[1].due, after.stages[1].track), (date(2027, 1, 15), "cart"))
        self.assertNotIn("Groundwork", after.quest.settings)
        self.assertEqual([s.sealed for s in after.stages], [False, False, True],
                         "critical Decide seals Credit; M0 is on a track of its own")  # fmt: skip
        self.assertTrue(draft_of(after).milestones[0].critical, "kept through Craft")

    def test_removing_a_ticked_step_takes_its_xp_and_is_warned_of(self) -> None:
        state = import_quest(self.board, CART)
        self.assertEqual(state.xp, STEP_XP)
        draft = draft_of(state)
        draft.milestones[0].steps[0].title = "   "  # blanked: removed
        self.assertEqual(losing(state, draft), [state.steps[0]])
        after = self.board.recraft(state.quest.id, draft)
        self.assertEqual((after.total, after.xp), (2, 0))
        draft = draft_of(after)
        draft.milestones.pop(0)
        self.assertEqual(losing(after, draft), [], "nothing ticked goes")
        self.assertEqual(self.board.recraft(after.quest.id, draft).total, 1)

    def test_reaching_a_milestone_by_reshaping_earns_its_bonus(self) -> None:
        state = import_quest(self.board, CART)
        draft = draft_of(state)
        draft.milestones[0].steps.pop()  # only the ticked step is left
        self.assertEqual(self.board.recraft(state.quest.id, draft).xp, STEP_XP + STAGE_BONUS)

    def test_another_quests_steps_cant_be_taken_into_a_draft(self) -> None:
        """A draft is data the window made: an id that isn't this quest's is a new step."""
        mine = import_quest(self.board, CART)
        theirs = self.board.craft(Draft("Other", milestones=[milestone("A", "Theirs")]))
        draft = draft_of(mine)
        draft.milestones[1].steps.append(DraftStep("Stolen?", theirs.steps[0].id, True))
        after = self.board.recraft(mine.quest.id, draft)
        added = after.steps[-1]
        self.assertNotEqual(added.id, theirs.steps[0].id)
        self.assertIsNone(added.done, "a new step starts unticked")
        self.assertEqual(self.board.quest(theirs.quest.id).steps, theirs.steps, "left alone")

    def test_sql_in_a_draft_is_only_text(self) -> None:
        evil = "x'); DROP TABLE quest_steps; --"
        state = self.board.craft(Draft(evil, milestones=[milestone(evil, evil)]))
        self.assertEqual((state.quest.title, state.stages[0].name, state.steps[0].title),
                         (evil, evil, evil))  # fmt: skip
        self.assertEqual(len(self.board.board()), 1)

    def test_a_quest_gone_meanwhile_cant_be_reshaped(self) -> None:
        state = import_quest(self.board, CART)
        self.board.delete(state.quest.id)
        with self.assertRaises(UserError):
            self.board.recraft(state.quest.id, draft_of(state))


if __name__ == "__main__":
    unittest.main()
