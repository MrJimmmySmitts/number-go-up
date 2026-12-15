"""Which duties a list shows, and whether each is done: weekly, monthly and yearly.

A duty counts as done on a day if it was logged that day, or later, before it next
came due: one done late covers the day it was missed
(:func:`~numbergoup.domain.schedule.covered`). A duty whose last due day passed
without it (even last period's, so a new week, month or year doesn't wipe it) is
missed, and shows once, as that day, to be done late; once done, its later days
show again (:func:`~numbergoup.domain.schedule.duty_days`).
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, timedelta

from numbergoup.domain.dated import due_dates, period_bounds
from numbergoup.domain.schedule import covered, duty_days, weekday_bit
from numbergoup.domain.tasks import DutyState, TaskState


def weekly_duties(
    states: Iterable[TaskState], logs: dict[int, set[date]], made: dict[int, date], today: date
) -> list[DutyState]:
    """Return this week's duties: today's first, then missed ones, then later this week.

    Args:
        states: The tasks as they stand today; only weekly duties are listed.
        logs: The days each task was logged, by id.
        made: The day each task was made, by id: one made today has missed nothing.
        today: Today.
    """
    monday = today - timedelta(days=today.weekday())
    fortnight = [monday + timedelta(days=offset) for offset in range(-7, 7)]
    duties: list[DutyState] = []
    for state in states:
        if not state.task.is_duty:
            continue
        due = [day for day in fortnight if state.task.weekdays & weekday_bit(day)]
        done = covered(due, logs.get(state.task.id, set()), monday + timedelta(days=7))
        shown = duty_days(due, done, today, new=made.get(state.task.id) == today)
        duties.extend(DutyState(state, day, day in done) for day in shown)
    return _in_order(duties, today)


def dated_duties(
    states: Iterable[TaskState], logs: dict[int, set[date]], today: date, *, yearly: bool
) -> list[DutyState]:
    """Return this month's monthly tasks, or this year's yearly ones, ordered as the weeklies.

    Each shows on its date this period, or on last period's if that was missed. A
    date before the schedule was set (``due_from``) was never due, so a task
    scheduled for the 1st on the 20th hasn't missed this month's.
    """
    duties: list[DutyState] = []
    for state in states:
        task = state.task
        if not task.is_dated or task.is_yearly != yearly:
            continue
        before, start, after = period_bounds(today, task.month)
        due = due_dates(task.month_day, task.month, before, after - timedelta(days=1))
        due = [day for day in due if task.due_from is None or day >= task.due_from]
        done = covered(due, logs.get(task.id, set()), after)
        shown = duty_days(due, done, today, start=start)
        duties.extend(DutyState(state, day, day in done) for day in shown)
    return _in_order(duties, today)


def _in_order(duties: list[DutyState], today: date) -> list[DutyState]:
    """Return ``duties`` with today's first, then missed ones, then later ones, by date."""

    def order(duty: DutyState) -> tuple[int, int, str]:
        if duty.day == today:
            group = 0
        elif duty.day < today:
            group = 1
        else:
            group = 2
        return group, duty.day.toordinal(), duty.task.title.casefold()

    return sorted(duties, key=order)
