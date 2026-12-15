"""Which weekdays a task is due, as bits."""

from __future__ import annotations

from datetime import date, timedelta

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
    if not due:  # a monthly or yearly task can have no date in the window
        return done
    for day, until in zip(due, [*due[1:], week_end], strict=True):
        if any(day <= log < until for log in logged):
            done.add(day)
    return done


def duty_days(
    due: list[date],
    done: set[date],
    today: date,
    *,
    new: bool = False,
    start: date | None = None,
) -> list[date]:
    """Return which of a duty's ``due`` days (last period's and this) its list shows.

    This period's days show, and last period's last one too until the duty is next
    due. If one before ``today`` isn't ``done``, it was missed: only the missed days
    (and today) show, to be done late, until they are. A ``new`` duty (made today)
    missed nothing. The period is the week, or the month or year that begins at
    ``start`` (:mod:`~numbergoup.domain.dated`).
    """
    monday = start or today - timedelta(days=today.weekday())
    shown = [day for day in due if day >= monday]
    last = [day for day in due if day < monday][-1:]
    if last and not any(day <= today for day in shown):
        shown = last + shown
    missed = [day for day in shown if day < today and day not in done and not new]
    if missed:
        return [day for day in shown if day in missed or day == today]
    return [day for day in shown if day >= monday]
