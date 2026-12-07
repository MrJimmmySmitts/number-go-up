"""The calendar's month and days (no toolkit): which dates a month shows, and what's on each.

A month is shown as six weeks, Monday first, so its grid never changes height:
the days before and after the month fill the first and last weeks.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from numbergoup.domain.events import Event

WEEKS_SHOWN = 6


@dataclass(frozen=True)
class CalendarDay:
    """What's on one day: your events, the duties still due, the tasks done, the journal.

    ``due`` is only filled for today and later: an earlier day shows what was done.
    """

    day: date
    events: tuple[Event, ...] = ()
    due: tuple[str, ...] = ()
    done: tuple[str, ...] = ()
    bullets: int = 0

    @property
    def empty(self) -> bool:
        """Return whether nothing is on the day."""
        return not (self.events or self.due or self.done or self.bullets)


def month_start(day: date) -> date:
    """Return the first day of ``day``'s month."""
    return day.replace(day=1)


def shift_month(first: date, months: int) -> date:
    """Return the first day of the month ``months`` after (or before) ``first``'s."""
    index = first.year * 12 + first.month - 1 + months
    return date(index // 12, index % 12 + 1, 1)


def month_dates(first: date) -> list[date]:
    """Return the dates shown for ``first``'s month: six weeks, from a Monday."""
    start = month_start(first)
    start -= timedelta(days=start.weekday())
    return [start + timedelta(days=offset) for offset in range(WEEKS_SHOWN * 7)]
