"""The monthly budget: categories planned each month, entries of money in and out, and a month.

A :class:`Category` is planned: so much income or spending each month. An
:class:`Entry` is money that came in or went out on a day, under a category's
name. Entries name their category rather than pointing at it, so an entry made
on another device, or one whose category has since been deleted, still means
something: it shows as unplanned.

:func:`build_month` puts a month's entries against the plan, category by
category, as :class:`BudgetLine` values in a :class:`MonthBudget`.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from enum import Enum

from numbergoup.domain.errors import UserError
from numbergoup.domain.text import clean_text

MAX_NAME_LENGTH = 40
MAX_NOTE_LENGTH = 200


class Flow(Enum):
    """Which way money goes: in (income) or out (spending)."""

    INCOME = "income"
    SPENDING = "spending"

    @property
    def label(self) -> str:
        """Return its name to show."""
        return "Income" if self is Flow.INCOME else "Spending"


@dataclass(frozen=True)
class Category:
    """Something planned each month: a name, which way the money goes, and how much (cents)."""

    id: int
    name: str
    flow: Flow
    amount: int


@dataclass(frozen=True)
class Entry:
    """Money in or out on a day, under a category's name, with a note if you like."""

    id: int
    day: date
    category: str
    flow: Flow
    amount: int
    note: str = ""


@dataclass(frozen=True)
class BudgetLine:
    """One category in a month: what was planned and what came in or went out."""

    name: str
    flow: Flow
    planned: int
    actual: int
    in_plan: bool = True

    @property
    def left(self) -> int:
        """Return what's left of the plan (negative when it's gone over)."""
        return self.planned - self.actual

    @property
    def share(self) -> float:
        """Return how much of the plan has been used, from 0 (more than 1 when over)."""
        if self.planned:
            return self.actual / self.planned
        return 1.0 if self.actual else 0.0


@dataclass(frozen=True)
class MonthBudget:
    """A month: each category's line, and the month's entries, newest first."""

    first: date
    lines: tuple[BudgetLine, ...]
    entries: tuple[Entry, ...]

    def planned(self, flow: Flow) -> int:
        """Return the month's planned income or spending."""
        return sum(line.planned for line in self.lines if line.flow is flow)

    def actual(self, flow: Flow) -> int:
        """Return the month's income or spending so far."""
        return sum(line.actual for line in self.lines if line.flow is flow)

    @property
    def left(self) -> int:
        """Return what's left: the month's income so far less its spending."""
        return self.actual(Flow.INCOME) - self.actual(Flow.SPENDING)

    @property
    def planned_left(self) -> int:
        """Return what the plan leaves: planned income less planned spending."""
        return self.planned(Flow.INCOME) - self.planned(Flow.SPENDING)


def build_month(
    first: date, categories: Iterable[Category], entries: Iterable[Entry]
) -> MonthBudget:
    """Return ``first``'s month: each category's line, then any unplanned ones.

    Names match whatever their case. Income comes before spending, each by name.
    An entry whose category isn't planned gets a line of its own.
    """
    planned: dict[tuple[Flow, str], BudgetLine] = {}
    for category in categories:
        key = (category.flow, category.name.casefold())
        line = planned.get(key)
        amount = category.amount + (line.planned if line else 0)  # the same name twice adds up
        planned[key] = BudgetLine(category.name, category.flow, amount, 0)
    spent: dict[tuple[Flow, str], int] = {}
    names: dict[tuple[Flow, str], str] = {}
    month = tuple(sorted(entries, key=lambda e: (e.day, e.id), reverse=True))
    for entry in month:
        key = (entry.flow, entry.category.casefold())
        spent[key] = spent.get(key, 0) + entry.amount
        names.setdefault(key, entry.category)
    lines = [
        BudgetLine(line.name, line.flow, line.planned, spent.get(key, 0))
        for key, line in planned.items()
    ]
    lines += [
        BudgetLine(names[key], key[0], 0, amount, in_plan=False)
        for key, amount in spent.items()
        if key not in planned
    ]
    lines.sort(key=lambda it: (it.flow is Flow.SPENDING, not it.in_plan, it.name.casefold()))
    return MonthBudget(first, tuple(lines), month)


def clean_name(text: str) -> str:
    """Tidy a category's name.

    Raises:
        UserError: If it's empty or too long.
    """
    return clean_text(text, "A category's name", MAX_NAME_LENGTH)


def clean_note(text: str) -> str:
    """Tidy an entry's note (it may be empty).

    Raises:
        UserError: If it's too long.
    """
    cleaned = " ".join(text.split())
    if len(cleaned) > MAX_NOTE_LENGTH:
        raise UserError(f"The note is too long (the limit is {MAX_NOTE_LENGTH} characters).")
    return cleaned
