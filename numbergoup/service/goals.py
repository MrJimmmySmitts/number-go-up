"""Savings goals: set them, put money towards them, and see a month's growth.

Amounts come as typed and are checked here, as are names; a goal's name is used
once, whatever its case. Each change notifies
:data:`~numbergoup.service.hub.TOPIC_BUDGET`, as the budget's do.
"""

from __future__ import annotations

from datetime import date, timedelta

from numbergoup.domain.budget import Flow
from numbergoup.domain.calendar import month_start, shift_month
from numbergoup.domain.errors import UserError
from numbergoup.domain.goals import (
    Contribution,
    Goal,
    GoalProgress,
    Growth,
    build_progress,
    clean_goal_name,
)
from numbergoup.domain.money import parse_amount
from numbergoup.service.hub import TOPIC_BUDGET, Hub
from numbergoup.storage.budget import BudgetStore
from numbergoup.storage.goals import GoalStore


class GoalService:
    """Keeps the savings goals, the money put towards them, and each month's growth."""

    def __init__(self, hub: Hub) -> None:
        """Work with ``hub``."""
        self._hub = hub
        self._store = GoalStore(hub.database)
        self._budget = BudgetStore(hub.database)

    # ----- reading -----

    def progress(self, day: date | None = None) -> list[GoalProgress]:
        """Return each goal with what's been put towards it (in ``day``'s month too).

        Goals not yet reached come first. ``day`` is today unless given.
        """
        first = month_start(day or self._hub.today())
        return build_progress(self._store.goals(), self._store.contributions(), first)

    def growth(self, day: date | None = None) -> Growth:
        """Return ``day``'s month (today's unless given): in, out, to goals, and free to grow."""
        first = month_start(day or self._hub.today())
        last = shift_month(first, 1) - timedelta(days=1)
        entries = self._budget.entries_between(first, last)
        return Growth(
            first=first,
            income=sum(e.amount for e in entries if e.flow is Flow.INCOME),
            spending=sum(e.amount for e in entries if e.flow is Flow.SPENDING),
            set_aside=self._store.set_aside_between(first, last),
        )

    # ----- goals -----

    def _named(self, name: str, *, besides: int | None = None) -> str:
        cleaned = clean_goal_name(name)
        for goal in self._store.goals():
            if goal.id != besides and goal.name.casefold() == cleaned.casefold():
                raise UserError(f"There's already a goal called “{goal.name}”.")
        return cleaned

    def _goal(self, goal_id: int) -> Goal:
        goal = self._store.goal(goal_id)
        if goal is None:
            raise UserError("That goal no longer exists.")
        return goal

    def add_goal(self, name: str, target: str, due: date | None = None) -> Goal:
        """Set a new goal: ``target`` as typed, reached by ``due`` if given."""
        goal = self._store.insert_goal(self._named(name), parse_amount(target), due)
        self._hub.notify(TOPIC_BUDGET)
        return goal

    def change_goal(self, goal_id: int, name: str, target: str, due: date | None) -> Goal:
        """Change a goal; the money put towards it follows its name."""
        old = self._goal(goal_id)
        self._store.update_goal(old, self._named(name, besides=goal_id), parse_amount(target), due)
        self._hub.notify(TOPIC_BUDGET)
        return self._goal(goal_id)

    def delete_goal(self, goal_id: int) -> Goal:
        """Take a goal away, and the money put towards it (free to grow again); return it."""
        goal = self._goal(goal_id)
        self._store.delete_goal(goal)
        self._hub.notify(TOPIC_BUDGET)
        return goal

    # ----- putting money towards them -----

    def put_towards(self, goal_id: int, amount: str, day: date | None = None) -> Contribution:
        """Put ``amount`` (as typed) towards a goal, on ``day`` (today unless given)."""
        goal = self._goal(goal_id)
        contribution = self._store.insert_contribution(
            day or self._hub.today(), goal, parse_amount(amount)
        )
        self._hub.notify(TOPIC_BUDGET)
        return contribution
