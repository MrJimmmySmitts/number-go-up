"""Streaks of consecutive days, and the bonus to XP and coin they earn."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, timedelta

STREAK_TIERS = ((3, 10), (7, 20), (14, 30), (30, 50), (60, 75), (100, 100), (365, 150))
"""The streak bonus's tiers: (days in a row, percent more XP and coin), lowest first.

Each tier holds until the next is reached; there's no cap beyond the last.
"""


def streak_bonus(days: int) -> int:
    """Return the bonus percentage for a streak ``days`` long, counting the day it pays on."""
    return max((percent for least, percent in STREAK_TIERS if days >= least), default=0)


def next_tier(days: int) -> tuple[int, int] | None:
    """Return the next tier above a streak ``days`` long: (days it comes at, percent).

    ``None`` once the last tier is reached.
    """
    return next(((least, pct) for least, pct in STREAK_TIERS if least > days), None)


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
