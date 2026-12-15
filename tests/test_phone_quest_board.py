"""Tests for the phone's Quest Board tab: the quests, one quest's steps, ticking and forms.

The page is a stand-in (see ``phone_fakes``); nothing here needs a phone.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from typing import Any

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
from checks import import_quest, unlock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import flet as ft
    from phone_fakes import FakeHost, check, find, fire, texts, walk

    from numbergoup.ui_mobile.views.quest_board_view import (
        ALL_QUESTS,
        NO_QUESTS_HERE,
        QuestBoardScreen,
    )
    from numbergoup.ui_mobile.views.quest_craft_view import CraftView
    from numbergoup.ui_mobile.views.quest_forms import StageForm, StepForm
    from numbergoup.ui_mobile.views.square_view import TownSquareScreen
except ImportError:  # the phone UI is optional on the desktop
    ft = None  # type: ignore[assignment]

from sealbox.keys import ScryptCost

from numbergoup.domain.quest_board import STAGE_BONUS, STEP_XP
from numbergoup.ui_mobile.companion import Companion

THURSDAY = date(2026, 12, 10)
PASSWORD = "correct horse battery"  # a test profile's password
QUICK = ScryptCost(n=2**10)
CART = """\
# Launch the coffee cart
From a plan to the first weekend.

## Advice
- [ ] Book a mentor session
  45 minutes, free.

## Money
- [ ] Order the credit reports
"""


@unittest.skipIf(ft is None, "Flet isn't installed")
class QuestBoardTabTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.companion = Companion(Path(self._dir.name), cost=QUICK, clock=lambda: THURSDAY)
        self.addCleanup(self.companion.lock)
        self.companion.create("Allo", PASSWORD)
        self.host = FakeHost(self.companion)
        self.screen = QuestBoardScreen(self.host)
        self.screen.refresh()

    def shown(self) -> list[str]:
        return texts(self.screen.control)

    def with_data(self, value: object) -> Any:
        return next(n for n in walk(self.screen.control) if getattr(n, "data", None) == value)

    def imported(self) -> int:
        """Add the cart's quest as the computer would (an import that came over in a sync)."""
        book = self.companion._book
        assert book is not None
        return import_quest(book.quest_board, CART).quest.id

    def test_an_empty_board_says_how_to_start(self) -> None:
        self.assertIn(NO_QUESTS_HERE, self.shown())
        check(self.screen.control)

    def test_a_quest_opens_and_its_steps_tick_off(self) -> None:
        quest_id = self.imported()
        self.screen.refresh()
        self.assertIn("0 / 2", self.shown())
        self.assertIn("Next: Book a mentor session", self.shown())
        fire(self.with_data(quest_id).on_click)
        check(self.screen.control)
        shown = self.shown()
        self.assertIn("Launch the coffee cart", shown)
        self.assertIn("From a plan to the first weekend.", shown)
        self.assertIn("ADVICE · 0 / 1", shown)
        self.assertIn("45 minutes, free.", shown)
        before = self.companion.quest(quest_id).xp
        box = self.with_data(self.companion.quest(quest_id).steps[0].id)
        box.value = True
        fire(box.on_change, ft.Event("change", box))
        pop_up = self.host.page.show_dialog.call_args.args[0]  # a milestone pops up
        self.assertIsInstance(pop_up, ft.SnackBar)
        said = texts(pop_up)
        self.assertEqual(said[:2], ["MILESTONE REACHED", "Advice"])
        self.assertEqual(
            said[-1],
            f"Book a mentor session: +{STEP_XP + STAGE_BONUS} XP. "
            "Milestone reached: Advice. Its bonus XP is yours.",
        )
        self.assertEqual(self.companion.quest(quest_id).xp, before + STEP_XP + STAGE_BONUS)
        rows = list(self.screen.list.controls)
        self.assertIn("1 of 2 steps · 55 XP earned", self.shown())
        box = self.with_data(self.companion.quest(quest_id).steps[0].id)
        box.value = False
        fire(box.on_change, ft.Event("change", box))
        self.assertEqual(self.companion.quest(quest_id).done, 0)
        kept = self.screen.list.controls
        self.assertTrue(all(a is b for a, b in zip(kept, rows, strict=True)), "ticking keeps it")
        back = next(
            n for n in walk(self.screen.control) if getattr(n, "content", "") == f"‹ {ALL_QUESTS}"
        )
        fire(back.on_click)
        self.assertIsNone(self.screen.open)
        self.assertFalse(
            any(row is mine for row in self.screen.list.controls for mine in rows),
            "the list starts again at the top",
        )

    def craft(self) -> CraftView:
        craft = self.screen.craft
        assert craft is not None
        return craft

    def test_crafting_a_quest_and_adding_steps(self) -> None:
        fire(self.with_data("craft").on_click)
        craft = self.craft()
        fire(self.with_data("craft").on_click)
        self.assertIn("goal", self.host.toasts[-1], "no goal: refused")
        goal = next(n for n in walk(self.screen.control) if getattr(n, "label", "") == "The goal")
        goal.value = "Plan the IT side"
        fire(goal.on_change, ft.Event("change", goal))
        fire(self.with_data("craft").on_click)
        self.assertIn("milestone 1 a name", self.host.toasts[-1])
        craft.remove_milestone(craft.draft.milestones[0])  # a goal alone: steps added later
        fire(self.with_data("craft").on_click)
        self.assertIsNone(self.screen.craft, "closed")
        quest_id = self.screen.open
        self.assertIsNotNone(quest_id)
        assert quest_id is not None
        step = StepForm(self.host, self.companion.quest(quest_id), self.screen.refresh)
        step.stage.value, step.title.value = "Setup", "Register an ABN"
        step.details.value = "On abr.gov.au"
        step.form.save()
        self.assertIn("Register an ABN", self.shown())
        empty = StepForm(self.host, self.companion.quest(quest_id), self.screen.refresh)
        empty.form.save()
        self.assertIn("can't be empty", self.host.toasts[-1])

    def test_crafting_milestones_and_steps_in_and_out(self) -> None:
        fire(self.with_data("craft").on_click)
        craft = self.craft()
        craft.draft.goal = "Bakery stall"
        first = craft.draft.milestones[0]
        first.name, first.steps[0].title = "Plan it", "Find a market"
        craft.add_step(first)
        first.steps[1].title = "Price the bread"
        craft.add_milestone()
        craft.draft.milestones[1].name = "Open"
        craft.draft.milestones[1].steps[0].title = "Bake"
        self.assertEqual(sum(t == "Step" for t in self.labels()), 3, "a field for each step")
        craft.remove_step(first, first.steps[0])
        fire(self.with_data("craft").on_click)
        state = self.companion.quest(self.screen.open or 0)
        self.assertEqual([(s.name, [x.title for x in s.steps]) for s in state.stages],
                         [("Plan it", ["Price the bread"]), ("Open", ["Bake"])])  # fmt: skip
        self.assertIn("Crafted “Bakery stall”: 2 steps.", self.host.toasts)

    def labels(self) -> list[str]:
        return [str(n.label) for n in walk(self.screen.control) if getattr(n, "label", None)]

    def test_reshaping_and_deleting_a_quest(self) -> None:
        quest_id = self.imported()
        self.screen.show_quest(quest_id)
        box = self.with_data(self.companion.quest(quest_id).steps[0].id)
        box.value = True
        fire(box.on_change, ft.Event("change", box))
        fire(self.with_data("recraft").on_click)
        craft = self.craft()
        self.assertIn("✓ Step (done)", self.labels())
        craft.draft.goal = "Launch the cart"
        craft.remove_milestone(craft.draft.milestones[0])
        fire(self.with_data("craft").on_click)
        self.assertIn("removes 1 ticked step(s)", " ".join(self.shown()), "asks first")
        fire(self.with_data("craft").on_click)
        self.assertIsNone(self.screen.craft)
        self.assertEqual(self.screen.open, quest_id)
        self.assertIn("Launch the cart", self.shown())
        self.assertEqual(self.companion.quest(quest_id).xp, 0)
        fire(self.with_data("recraft").on_click)
        fire(self.with_data("delete-quest").on_click)
        self.assertIn("Delete “Launch the cart”?", " ".join(self.shown()), "asks first")
        fire(self.with_data("delete-quest").on_click)
        self.assertIn("Deleted the quest “Launch the cart”.", self.host.toasts)
        self.assertIsNone(self.screen.open, "back to the list: it's gone")
        self.assertIn(NO_QUESTS_HERE, self.shown())

    def test_milestones_seal_notes_show_and_milestones_get_a_day_and_track(self) -> None:
        quest_id = self.imported()
        self.screen.show_quest(quest_id)
        first = self.companion.quest(quest_id).steps[0]
        form = StepForm(self.host, self.companion.quest(quest_id), self.screen.refresh, first)
        form.notes.value = "Asked Sam: Thursday."
        form.details.value = "See https://example.org/mentor."
        form.form.save()
        shown = self.shown()
        self.assertIn("✎ Asked Sam: Thursday.", shown)
        later = self.companion.quest(quest_id).steps[1]
        self.assertFalse(self.with_data(later.id).disabled, "only a critical milestone seals")
        linked = [
            span.url
            for node in walk(self.screen.control)
            for span in (getattr(node, "spans", None) or [])
        ]
        self.assertIn("https://example.org/mentor", linked)
        state = self.companion.quest(quest_id)
        advice = StageForm(self.host, state, state.stages[0], self.screen.refresh)
        advice.critical.value = True
        advice.form.save()
        self.assertTrue(self.with_data(later.id).disabled, "sealed until Advice is reached")
        shown = self.shown()
        self.assertIn("Sealed: reach the critical milestone “Advice” first.", shown)
        self.assertIn("🔒 Order the credit reports", shown)
        state = self.companion.quest(quest_id)
        stage = StageForm(self.host, state, state.stages[1], self.screen.refresh)
        stage.day.set_day(date(2027, 2, 1))
        stage.form.save()
        self.assertIn("🔒 MONEY · 0 / 1 · BY 1 FEB 2027", self.shown())
        box = self.with_data(first.id)
        box.value = True
        fire(box.on_change, ft.Event("change", box))
        self.assertFalse(self.with_data(later.id).disabled, "open once Advice is reached")
        self.assertIn("◆ ADVICE · 1 / 1 · CRITICAL", self.shown())
        self.host.sounds.reward.assert_called()

    def test_a_steps_marks_are_set_in_its_form_and_lock_it(self) -> None:
        quest_id = self.imported()
        book = self.companion._book
        assert book is not None
        book.quest_board.add_step(quest_id, "Write the questions", stage="Advice")
        self.screen.show_quest(quest_id)
        state = self.companion.quest(quest_id)
        written = state.steps[1]
        form = StepForm(self.host, state, self.screen.refresh, written)
        self.assertEqual((form.milestone.value, form.critical.value), (False, False))
        form.critical.value = True
        form.form.save()
        marked = self.companion.quest(quest_id).steps[1]
        self.assertEqual((marked.milestone, marked.critical), (False, True))
        self.assertTrue(self.with_data(written.id).disabled, "after the mentor session")
        shown = self.shown()
        self.assertIn("🔒 ‼ Write the questions", shown)
        self.assertIn("Critical: done in order, after “Book a mentor session”.", shown)

    def test_the_main_quest_goes_on_the_town_square(self) -> None:
        book = self.companion._book
        assert book is not None
        self.addCleanup(unlock(book))
        quest_id = self.imported()
        self.screen.show_quest(quest_id)
        fire(self.with_data("main").on_click)
        self.assertIn("Main Quest", self.host.toasts[-1])
        square = TownSquareScreen(self.host)
        square.refresh()
        shown = texts(square.control)
        self.assertIn("Book a mentor session", shown)
        done = next(n for n in walk(square.control) if getattr(n, "data", None) == "main-quest")
        fire(done.on_click)
        self.assertEqual(self.companion.quest(quest_id).done, 1)
        self.host.sounds.reward.assert_called()
        self.assertIn("Order the credit reports", texts(square.control))
        side = find(square.control, ft.SegmentedButton, data="side")
        self.assertEqual(side.selected, ["quest"])
        side.selected = ["challenges"]
        fire(side.on_change)
        self.assertNotIn("Order the credit reports", texts(square.control), "a peek instead")
        self.assertEqual(self.companion.board_side(), "challenges")
        side = find(square.control, ft.SegmentedButton, data="side")
        side.selected = ["quest"]
        fire(side.on_change)
        self.assertIn("Order the credit reports", texts(square.control))
        self.screen.show_quest(quest_id)
        fire(self.with_data("main").on_click)
        square.refresh()
        self.assertNotIn("Order the credit reports", texts(square.control))

    def test_adding_a_quest_from_the_tome(self) -> None:
        from numbergoup.quest_tome import tome

        fire(self.with_data("tome").on_click)
        self.assertTrue(self.screen.tome_open)
        shown = self.shown()
        self.assertTrue(all(q.plan.title in shown for q in tome()))
        fire(self.with_data(tome()[0].key).on_click)
        self.assertFalse(self.screen.tome_open)
        self.assertIsNotNone(self.screen.open, "the new quest opens")
        self.assertIn(tome()[0].plan.title, self.shown())


if __name__ == "__main__":
    unittest.main()
