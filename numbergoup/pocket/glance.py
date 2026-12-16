"""The Town Square's widgets on the phone, as plain data (no toolkit).

The Town Square is the phone's home: besides the character, the journal and the board,
small widgets show the most used parts of the other tabs at a glance. Coming up (today's
and tomorrow's events and day notes), the latest note, and the Coffers this month
(once they're used: money in and out, and the goal nearest done). The Main Quest
already has its card on the board.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from numbergoup.domain.budget import Flow
from numbergoup.domain.calendar import CalendarDay
from numbergoup.domain.goals import GoalProgress
from numbergoup.domain.notes import Note
from numbergoup.service.book import Book

GLANCE_DAYS = 2
"""How many days Coming up shows on the Town Square: today and tomorrow."""


@dataclass(frozen=True)
class Coffers:
    """The Coffers this month: money in and out so far, and the goal nearest done."""

    first: date
    money_in: int
    money_out: int
    goal: GoalProgress | None


@dataclass(frozen=True)
class Glance:
    """What the Town Square's widgets show."""

    coming: tuple[CalendarDay, ...]
    """Today's and tomorrow's days with an event or a note (none: nothing planned)."""
    note: Note | None
    """The note changed last (``None``: no notes)."""
    coffers: Coffers | None
    """``None`` until the Coffers are used (a goal, a plan, or money in or out)."""


def glance_of(book: Book) -> Glance:
    """Read the Town Square's widgets from ``book``."""
    today = book.today()
    soon = today + timedelta(days=GLANCE_DAYS - 1)
    coming = tuple(day for day in book.calendar.upcoming() if day.day <= soon)
    notes = book.notes.all()
    return Glance(coming, notes[0] if notes else None, _coffers(book, today))


def _coffers(book: Book, today: date) -> Coffers | None:
    """Return this month in the Coffers, or ``None`` if they've never been used."""
    goals = book.goals.progress()
    month = book.budget.month(today)
    if not (goals or month.lines or month.entries):
        return None
    open_goals = [goal for goal in goals if not goal.reached]
    nearest = max(open_goals, key=lambda goal: goal.share, default=None)
    return Coffers(month.first, month.actual(Flow.INCOME), month.actual(Flow.SPENDING), nearest)
