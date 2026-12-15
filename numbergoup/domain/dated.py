"""Monthly and yearly tasks: the dates they fall due, their periods, and their names.

A monthly task is due on a day of the month (``month_day``, 1 to 31); a yearly one
on a day of one month (``month``, 1 to 12) as well. A day the month doesn't have
falls on its last day: the 31st is 30 April, and 29 February is 28 February
outside leap years. A month or year is the task's period, as a week is a duty's.
"""

from __future__ import annotations

import calendar
from datetime import date, timedelta

MONTH_NAMES = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
               "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")  # fmt: skip
LONGEST_MONTH = 31
LEAP_YEAR = 2024
"""A leap year, to check a yearly date against: 29 February is allowed."""
ENDINGS = {1: "st", 2: "nd", 3: "rd"}
TEENS = range(11, 14)  # 11th, 12th and 13th, not 11st


def is_dated(month_day: int, month: int) -> bool:
    """Return whether ``month_day`` and ``month`` make a monthly or yearly schedule."""
    return 1 <= month_day <= LONGEST_MONTH and 0 <= month <= len(MONTH_NAMES)


def fits(month_day: int, month: int) -> bool:
    """Return whether the schedule names a real day (no 31 April; 29 February is one)."""
    if not is_dated(month_day, month):
        return False
    return month == 0 or month_day <= calendar.monthrange(LEAP_YEAR, month)[1]


def on_day(year: int, month: int, month_day: int) -> date:
    """Return ``month_day`` of ``month`` in ``year``, or the month's last day if it's short."""
    return date(year, month, min(month_day, calendar.monthrange(year, month)[1]))


def period_bounds(today: date, month: int) -> tuple[date, date, date]:
    """Return when the last period, this one and the next begin, for ``today``.

    Periods are months for a monthly task (``month`` 0) and years for a yearly one.
    """
    if month:
        return date(today.year - 1, 1, 1), date(today.year, 1, 1), date(today.year + 1, 1, 1)
    start = today.replace(day=1)
    before = (start - timedelta(days=1)).replace(day=1)
    after = (start + timedelta(days=LONGEST_MONTH + 1)).replace(day=1)
    return before, start, after


def due_dates(month_day: int, month: int, first: date, last: date) -> list[date]:
    """Return the days from ``first`` to ``last`` (both included) the task is due, in order."""
    if not is_dated(month_day, month) or last < first:
        return []
    found = []
    year, number = first.year, first.month
    while (year, number) <= (last.year, last.month):
        if month in (0, number):
            day = on_day(year, number, month_day)
            if first <= day <= last:
                found.append(day)
        year, number = (year + 1, 1) if number == len(MONTH_NAMES) else (year, number + 1)
    return found


def ordinal(number: int) -> str:
    """Return ``1st``, ``2nd``, ``3rd``, ``11th``, ``22nd`` and so on."""
    suffix = "th" if number % 100 in TEENS else ENDINGS.get(number % 10, "th")
    return f"{number}{suffix}"


def describe_dated(month_day: int, month: int) -> str:
    """Describe the schedule: ``Monthly on the 15th`` or ``Yearly on 3 Mar``."""
    if not is_dated(month_day, month):
        return "Not scheduled"
    if month:
        return f"Yearly on {month_day} {MONTH_NAMES[month - 1]}"
    return f"Monthly on the {ordinal(month_day)}"
