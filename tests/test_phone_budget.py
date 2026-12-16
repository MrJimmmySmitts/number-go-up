"""Tests for the phone's Coffers tab: goals, growth, quick money, and the month, entries and plan.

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
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import flet as ft
    from phone_fakes import FakeHost, check, fire, texts, walk

    from numbergoup.ui_mobile.views.budget_forms import (
        GROWTH,
        CategoryForm,
        EntryForm,
        GoalForm,
        MoneyForm,
        TowardsForm,
    )
    from numbergoup.ui_mobile.views.budget_view import GOALS, MONEY, BudgetScreen
    from numbergoup.ui_mobile.views.money_view import ENTRIES, MONTH, PLAN
except ImportError:  # the phone UI is optional on the desktop
    ft = None  # type: ignore[assignment]

from sealbox.keys import ScryptCost

from numbergoup.domain.budget import Flow
from numbergoup.ui_mobile.companion import Companion
from numbergoup.wording.budget import NO_ENTRIES, NO_GOALS, NO_PLAN

THURSDAY = date(2026, 12, 10)
PASSWORD = "correct horse battery"  # a test profile's password
QUICK = ScryptCost(n=2**10)


@unittest.skipIf(ft is None, "Flet isn't installed")
class BudgetTabTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.companion = Companion(Path(self._dir.name), cost=QUICK, clock=lambda: THURSDAY)
        self.addCleanup(self.companion.lock)
        self.companion.create("Allo", PASSWORD)
        self.host = FakeHost(self.companion)
        self.screen = BudgetScreen(self.host)
        self.screen.refresh()

    def shown(self) -> list[str]:
        return texts(self.screen.control)

    def button(self, label: str) -> Any:
        for node in walk(self.screen.control):
            if getattr(node, "content", None) == label and hasattr(node, "on_click"):
                return node
        raise AssertionError(f"No button {label!r} in {self.shown()}")

    def test_goals_growth_and_putting_money_towards_them(self) -> None:
        self.assertIn(NO_GOALS, self.shown())
        self.assertTrue(self.button("Send to goal").disabled, "no goal and nothing free")
        fresh = self.screen.fresh
        form = GoalForm(self.host, self.screen.refresh, fresh=fresh)
        form.name.value, form.target.value = "Holiday", "3,000"
        form.due.set_day(date(2027, 6, 30))
        form.form.save()
        (holiday,) = self.companion.goals()
        lit = self.host.colours.primary_soft
        self.assertEqual(fresh.rows[("goal", holiday.goal.id)].bgcolor, lit, "arrives lit")
        income = MoneyForm(self.host, Flow.INCOME, self.screen.refresh, fresh=fresh)
        income.category.value, income.amount.value = "Wages", "3,200"
        income.form.save()
        self.assertEqual(fresh.rows[GROWTH].bgcolor, lit, "what's free to grow, lit")
        self.assertEqual(self.host.toasts, [], "no pop-ups: the rows show it")
        check(self.screen.control)
        shown = self.shown()
        self.assertIn("Holiday", shown)
        self.assertIn("0%", shown)
        self.assertIn("3,200.00", shown, "free to grow")
        self.assertIn("In 3,200.00 · Out 0.00", shown)
        send = self.button("Send to goal")
        self.assertFalse(send.disabled)

        fire(send.on_click)
        chooser = self.host.page.show_dialog.call_args.args[0]
        (choice,) = chooser.content.controls
        fire(choice.on_click)
        self.assertFalse(chooser.open, "the choice closes")
        towards = self.host.page.show_dialog.call_args.args[0]
        self.assertEqual(towards.title.value, "Put towards Holiday")
        amount = towards.content.controls[0]
        self.assertEqual(amount.value, "3,200.00", "all that's free")
        amount.value = "1,200"
        fire(towards.actions[-1].on_click)  # Save
        lit = self.host.colours.primary_soft
        self.assertEqual(self.screen.fresh.rows[("goal", holiday.goal.id)].bgcolor, lit)
        shown = self.shown()
        self.assertIn("40%", shown)
        self.assertIn("2,000.00", shown, "less free")
        self.assertIn(
            "1,200.00 of 3,000.00  ·  1,800.00 to go · 257.15 a month to reach it by Jun 2027",
            shown,
        )

    def test_refusals_keep_the_form_open(self) -> None:
        goal = self.companion.add_goal("Laptop", "1500")
        towards = TowardsForm(self.host, goal, self.screen.refresh)
        towards.show()
        towards.form.dialog.open = True  # as the page does
        towards.amount.value = "lots"
        towards.form.save()
        self.assertIn("Write an amount", self.host.toasts[-1])
        self.assertTrue(towards.form.dialog.open, "still open")
        money = MoneyForm(self.host, Flow.SPENDING, self.screen.refresh)
        money.category.value, money.amount.value = "", "5"
        money.form.save()
        self.assertTrue(self.host.toasts[-1])
        dupe = GoalForm(self.host, self.screen.refresh)
        dupe.name.value, dupe.target.value = "laptop", "10"
        dupe.form.save()
        self.assertIn("already a goal", self.host.toasts[-1])

    def test_changing_and_deleting_a_goal_asks_first(self) -> None:
        goal = self.companion.add_goal("Holiday", "3000", date(2027, 6, 30))
        self.screen.refresh()
        card = next(n for n in walk(self.screen.control) if getattr(n, "data", None) == goal.id)
        fire(card.on_click)
        form = GoalForm(self.host, self.screen.refresh, goal)
        self.assertEqual((form.name.value, form.target.value), ("Holiday", "3,000.00"))
        fire(form.due.clear_button.on_click)
        form.name.value = "Japan"
        form.form.save()
        (progress,) = self.companion.goals()
        self.assertEqual((progress.goal.name, progress.goal.due), ("Japan", None))
        form = GoalForm(self.host, self.screen.refresh, progress.goal)
        form.form.delete()
        self.assertTrue(form.form.question.visible, "asks first")
        self.assertEqual(len(self.companion.goals()), 1)
        form.form.delete()
        self.assertEqual(self.companion.goals(), [])
        self.assertEqual(self.host.toasts, [], "its card leaves instead")

    def test_quick_expense_chips_fill_the_category(self) -> None:
        self.companion.add_category("Groceries", Flow.SPENDING, "400")
        self.companion.add_category("Wages", Flow.INCOME, "3000")
        form = MoneyForm(self.host, Flow.SPENDING, self.screen.refresh)
        chips = form.chips.controls  # type: ignore[attr-defined]
        self.assertEqual([c.content for c in chips], ["Groceries"], "only spending")
        fire(chips[0].on_click)
        self.assertEqual(form.category.value, "Groceries")
        form.amount.value, form.note.value = "45", "market"
        form.form.save()
        self.assertEqual(self.companion.budget_month(THURSDAY).entries[0].note, "market")
        self.assertEqual(self.host.toasts, [])

    def test_the_money_views(self) -> None:
        self.screen.show_view(MONEY)
        check(self.screen.control)
        self.assertIn(NO_PLAN, self.shown())
        self.assertIn("December 2026", self.shown())
        self.companion.add_category("Wages", Flow.INCOME, "3000")
        self.companion.add_category("Groceries", Flow.SPENDING, "400")
        self.companion.add_entry(THURSDAY, "Wages", "3000")
        self.companion.add_entry(THURSDAY, "Groceries", "450", "market")
        self.screen.refresh()
        check(self.screen.control)
        shown = self.shown()
        self.assertIn("2,550.00 left", shown)
        self.assertIn("In 3,000.00 of 3,000.00 · Out 450.00 of 400.00", shown)
        self.assertIn("450.00 of 400.00 · 50.00 over", shown)

        self.screen.money.show_view(ENTRIES)
        check(self.screen.control)
        shown = self.shown()
        self.assertIn("−450.00", shown)
        self.assertIn("Thu 10 Dec · market", shown)
        self.screen.money.show_view(PLAN)
        check(self.screen.control)
        self.assertIn("Groceries · 400.00 a month", self.shown())
        self.assertIn("SPENDING", self.shown())

        self.screen.money.step(-1)
        self.screen.money.show_view(ENTRIES)
        self.assertIn("November 2026", self.shown())
        self.assertIn(NO_ENTRIES, self.shown())
        self.screen.money.new_entry()
        self.screen.money.go_this_month()
        self.assertIn("December 2026", self.shown())
        self.screen.money.show_view("nonsense")
        self.assertEqual(self.screen.money.view, MONTH)
        self.screen.show_view(GOALS)
        self.assertFalse(self.button("New goal").disabled)

    def test_entries_are_added_changed_and_deleted(self) -> None:
        self.companion.add_category("Groceries", Flow.SPENDING, "400")
        november = date(2026, 11, 1)
        form = EntryForm(self.host, november, self.screen.refresh)
        form.category.value, form.amount.value = "groceries", "20"
        form.form.save()
        (entry,) = self.companion.budget_month(november).entries
        self.assertEqual((entry.day, entry.amount), (november, 2000))
        change = EntryForm(self.host, THURSDAY, self.screen.refresh, entry)
        self.assertEqual((change.amount.value, change.day.day), ("20.00", november))
        change.amount.value = "25"
        change.note.value = "bread"
        change.form.save()
        (entry,) = self.companion.budget_month(november).entries
        self.assertEqual((entry.amount, entry.note), (2500, "bread"))
        EntryForm(self.host, THURSDAY, self.screen.refresh, entry).form.delete()
        self.assertEqual(self.companion.budget_month(november).entries, ())
        refused = EntryForm(self.host, THURSDAY, self.screen.refresh)
        refused.category.value, refused.amount.value = "Not planned", "5"
        refused.form.save()
        self.assertTrue(self.host.toasts[-1])

    def test_categories_are_planned_changed_and_taken_out(self) -> None:
        form = CategoryForm(self.host, self.screen.refresh)
        form.name.value, form.amount.value = "Wages", "3,200"
        form.flow.selected = [Flow.INCOME.value]
        form.form.save()
        (wages,) = self.companion.categories()
        self.assertEqual((wages.flow, wages.amount), (Flow.INCOME, 320000))
        change = CategoryForm(self.host, self.screen.refresh, wages)
        change.name.value = "Salary"
        change.form.save()
        self.assertEqual(self.companion.categories()[0].name, "Salary")
        gone = CategoryForm(self.host, self.screen.refresh, self.companion.categories()[0])
        gone.form.delete()
        gone.form.delete()
        self.assertEqual(self.companion.categories(), [])
        self.assertEqual(self.host.toasts, [])


if __name__ == "__main__":
    unittest.main()
