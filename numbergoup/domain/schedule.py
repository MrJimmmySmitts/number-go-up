"""Which weekdays a task is due, as bits."""

from __future__ import annotations

from datetime import date

WEEKDAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


EVERY_DAY = 0b1111111


def weekday_bit(day: date) -> int:
    """Return the schedule bit for ``day``'s weekday (Monday is bit 0)."""
    return 1 << day.weekday()


def describe_schedule(weekdays: int) -> str:
    """Describe a weekday mask, such as ``Every day``, ``Thu`` or ``Mon, Wed & Fri``."""
    if weekdays & EVERY_DAY == EVERY_DAY:
        return "Every day"
    names = [name for index, name in enumerate(WEEKDAY_NAMES) if weekdays & (1 << index)]
    if not names:
        return "Not scheduled"
    if len(names) == 1:
        return names[0]
    return ", ".join(names[:-1]) + " & " + names[-1]


def covered(due: list[date], logged: set[date], week_end: date) -> set[date]:
    """Return which of a duty's ``due`` days are done, from the days it was ``logged``.

    A log on a due day covers that day; one after it, before the duty is next due
    (or the week ends, at ``week_end``), covers it too: done late. So each log covers
    at most one day.
    """
    done: set[date] = set()
    for day, until in zip(due, [*due[1:], week_end], strict=True):
        if any(day <= log < until for log in logged):
            done.add(day)
    return done
