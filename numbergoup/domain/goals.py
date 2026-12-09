"""Savings goals: something to grow money towards, and the money put towards it.

A :class:`Goal` is a name, a target (in cents) and, if you like, a day to reach
it by. A :class:`Contribution` is money put towards a goal on a day. Like the
budget's entries, a contribution names its goal rather than pointing at it, so
one made on another device still finds it; renaming a goal takes its
contributions along, and deleting a goal deletes them.

:class:`GoalProgress` is a goal with what's been put towards it, and
:class:`Growth` is a month's money: what came in, went out and was put towards
goals, and what's left free to grow.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from numbergoup.domain.budget import MAX_NAME_LENGTH
from numbergoup.domain.text import clean_text


@dataclass(frozen=True)
class Goal:
    """Something to save for: a name, a target in cents, and a day to reach it by (if any)."""

    id: int
    name: str
    target: int
    due: date | None = None


@dataclass(frozen=True)
class Contribution:
    """Money put towards a goal (named) on a day, in cents."""

    id: int
    day: date
    goal: str
    amount: int


def months_left(today: date, due: date) -> int:
    """Return how many months there are to save in, this one included (at least 1)."""
    return max(1, (due.year - today.year) * 12 + due.month - today.month + 1)


@dataclass(frozen=True)
class GoalProgress:
    """A goal, and what's been put towards it: in all, and in the month shown."""

    goal: Goal
    saved: int
    this_month: int = 0

    @property
    def left(self) -> int:
        """Return what's still to save (0 once it's reached)."""
        return max(self.goal.target - self.saved, 0)

    @property
    def share(self) -> float:
        """Return how much of the target is saved, from 0 to 1."""
        return min(self.saved / self.goal.target, 1.0) if self.goal.target else 1.0

    @property
    def reached(self) -> bool:
        """Return whether the target has been reached."""
        return self.saved >= self.goal.target

    def monthly(self, today: date) -> int | None:
        """Return what to put in a month to reach it by its day (``None``: no day, or reached)."""
        if self.goal.due is None or self.reached:
            return None
        months = months_left(today, self.goal.due)
        return -(-self.left // months)  # rounded up, so it's reached in time


@dataclass(frozen=True)
class Growth:
    """A month's money, in cents: in, out, put towards goals, and what's free to grow."""

    first: date
    income: int
    spending: int
    set_aside: int

    @property
    def free(self) -> int:
        """Return what's left to grow: income less spending less what went to goals."""
        return self.income - self.spending - self.set_aside


def build_progress(
    goals: Iterable[Goal], contributions: Iterable[Contribution], first: date
) -> list[GoalProgress]:
    """Return each goal with what's been put towards it, in all and in ``first``'s month.

    Contributions find their goal by name, whatever its case. Goals not yet
    reached come first, then by name.
    """
    saved: dict[str, int] = {}
    month: dict[str, int] = {}
    for contribution in contributions:
        key = contribution.goal.casefold()
        saved[key] = saved.get(key, 0) + contribution.amount
        if (contribution.day.year, contribution.day.month) == (first.year, first.month):
            month[key] = month.get(key, 0) + contribution.amount
    found = [
        GoalProgress(goal, saved.get(goal.name.casefold(), 0), month.get(goal.name.casefold(), 0))
        for goal in goals
    ]
    found.sort(key=lambda it: (it.reached, it.goal.name.casefold()))
    return found


def clean_goal_name(text: str) -> str:
    """Tidy a goal's name.

    Raises:
        UserError: If it's empty or too long.
    """
    return clean_text(text, "A goal's name", MAX_NAME_LENGTH)
