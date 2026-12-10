"""The Coffers tab's actions: goals and growth, quick money, and the month, entries and plan.

:class:`Purse` is the part of the companion the phone's Coffers uses, the same
as the desktop's panel can do. Amounts are passed as typed; the services check
them. Each change asks for a sync.
"""

from __future__ import annotations

from datetime import date

from numbergoup.domain.budget import Category, Entry, Flow, MonthBudget
from numbergoup.domain.goals import Contribution, Goal, GoalProgress, Growth
from numbergoup.ui_mobile.companion_parts.open_profile import OpenProfile


class Purse(OpenProfile):
    """The companion's budget actions (a part of it)."""

    # ----- goals -----

    def goals(self) -> list[GoalProgress]:
        """Return each goal and how far along it is, those not yet reached first."""
        return self._with_book(lambda book: book.goals.progress())

    def growth(self) -> Growth:
        """Return this month's money in, out, to goals, and what's free to grow."""
        return self._with_book(lambda book: book.goals.growth())

    def add_goal(self, name: str, target: str, due: date | None = None) -> Goal:
        """Set a new goal."""
        return self._change(lambda book: book.goals.add_goal(name, target, due))

    def change_goal(self, goal_id: int, name: str, target: str, due: date | None) -> Goal:
        """Change a goal's name, target and day."""
        return self._change(lambda book: book.goals.change_goal(goal_id, name, target, due))

    def delete_goal(self, goal_id: int) -> Goal:
        """Take a goal away, freeing what was put towards it."""
        return self._change(lambda book: book.goals.delete_goal(goal_id))

    def put_towards(self, goal_id: int, amount: str) -> Contribution:
        """Put ``amount`` towards a goal, today."""
        return self._change(lambda book: book.goals.put_towards(goal_id, amount))

    def record(self, flow: Flow, category: str, amount: str, note: str = "") -> Entry:
        """Put money in or out today; a new category is planned at nothing."""
        return self._change(
            lambda book: book.budget.record(book.today(), flow, category, amount, note)
        )

    # ----- the month, entries and plan -----

    def budget_month(self, day: date) -> MonthBudget:
        """Return ``day``'s month against the plan, with its entries."""
        return self._with_book(lambda book: book.budget.month(day))

    def categories(self) -> list[Category]:
        """Return the plan's categories."""
        return self._with_book(lambda book: book.budget.categories())

    def add_category(self, name: str, flow: Flow, amount: str) -> Category:
        """Plan a category: ``amount`` a month in or out."""
        return self._change(lambda book: book.budget.add_category(name, flow, amount))

    def change_category(self, category_id: int, name: str, flow: Flow, amount: str) -> Category:
        """Change a category; its entries follow its name."""
        return self._change(
            lambda book: book.budget.change_category(category_id, name, flow, amount)
        )

    def delete_category(self, category_id: int) -> Category:
        """Take a category out of the plan (its entries stay, not in the plan)."""
        return self._change(lambda book: book.budget.delete_category(category_id))

    def add_entry(self, day: date, category: str, amount: str, note: str = "") -> Entry:
        """Put money in or out on ``day`` under a planned category."""
        return self._change(lambda book: book.budget.add_entry(day, category, amount, note))

    def change_entry(
        self, entry_id: int, *, day: date, category: str, amount: str, note: str
    ) -> Entry:
        """Change an entry's day, category, amount and note."""
        return self._change(
            lambda book: book.budget.change_entry(
                entry_id, day=day, category=category, amount=amount, note=note
            )
        )

    def delete_entry(self, entry_id: int) -> Entry:
        """Take an entry out; return it as it was."""
        return self._change(lambda book: book.budget.delete_entry(entry_id))
