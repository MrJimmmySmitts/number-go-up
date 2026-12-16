"""Streaks of consecutive days, and the XP bonus they earn."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, timedelta

STREAK_BONUS_STEP = 10


STREAK_BONUS_CAP = 5


def streak_bonus(earlier_days: int) -> int:
    """Return the XP bonus percentage for a streak of ``earlier_days`` before today."""
    return min(earlier_days, STREAK_BONUS_CAP) * STREAK_BONUS_STEP


def with_bonus(xp: int, bonus_percent: int) -> int:
    """Return ``xp`` raised by ``bonus_percent``."""
    return round(xp * (100 + bonus_percent) / 100)


def run_ending(days: set[date], last: date) -> int:
    """Return how many consecutive days in ``days`` end on ``last``."""
    count = 0
    while last - timedelta(days=count) in days:
        count += 1
    return count


def current_streak(days: set[date], today: date) -> int:
    """Return the live streak: it counts today, or ends yesterday if today isn't done yet."""
    return run_ending(days, today) or run_ending(days, today - timedelta(days=1))


def longest_streak(days: Iterable[date]) -> tuple[int, date | None]:
    """Return the longest run of consecutive days, and the day it ended."""
    best, best_end, run, previous = 0, None, 0, None
    for day in sorted(set(days)):
        run = run + 1 if previous is not None and day - previous == timedelta(days=1) else 1
        if run > best:
            best, best_end = run, day
        previous = day
    return best, best_end


def week_of(day: date) -> date:
    """Return the Monday that starts ``day``'s week."""
    return day - timedelta(days=day.weekday())


def week_streaks(days: Iterable[date], today: date) -> tuple[int, int]:
    """Return the live and the longest runs of weeks with a day in ``days``.

    A weekly duty's streak counts weeks, not days: a week counts once it's done at
    least once in it. The live run counts this week, or ends last week if this week
    isn't done yet.
    """
    weeks = {week_of(day) for day in days}
    this_week = week_of(today)

    def ending(last: date) -> int:
        count = 0
        while last - timedelta(weeks=count) in weeks:
            count += 1
        return count

    ends = (week for week in weeks if week + timedelta(weeks=1) not in weeks)
    longest = max((ending(week) for week in ends), default=0)
    return ending(this_week) or ending(this_week - timedelta(weeks=1)), longest
