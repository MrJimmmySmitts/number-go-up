"""Coin: what finished tasks pay, to spend in the Town Square.

About one finished task in :data:`CRITICAL_ODDS` is a *critical* and pays double.
Which ones is worked out from the task's title and the day it was done, not drawn at
random, so every synced device agrees on the balance, and undoing and redoing a task
on the same day can't fish for one.

A task kept up day after day pays its streak's bonus in coin as in XP
(:func:`~numbergoup.domain.streaks.streak_bonus`), from :data:`STREAK_COIN_FROM` on, so
the coin earned before then stays as it was. The same task (by title) pays once a day,
however many copies of it were made.
"""

from __future__ import annotations

import hashlib
import math
from collections.abc import Iterable
from datetime import date
from typing import NamedTuple

from numbergoup.domain.rarity import Rarity
from numbergoup.domain.streaks import run_ending, streak_bonus

COIN_DIVISOR = 10
"""A task pays its rarity's XP divided by this, rounded up."""

CRITICAL_ODDS = 20
"""One finished task in this many, on average, is a critical."""

CRITICAL_MULTIPLIER = 2
"""What a critical multiplies a task's coin by."""

STREAK_COIN_FROM = date(2026, 12, 16)
"""The first day a streak's bonus is paid in coin (the coin earned before stays as it was)."""


class Done(NamedTuple):
    """A task done on a day: what its coin is worked out from."""

    rarity: Rarity
    title: str
    day: date
    task: int
    """The task's id, whose days in a row make its streak."""


def coin_for(rarity: Rarity) -> int:
    """Return the coin a task of ``rarity`` pays each time it's done."""
    return math.ceil(rarity.xp / COIN_DIVISOR)


def is_critical(title: str, day: date) -> bool:
    """Return whether finishing the task called ``title`` on ``day`` is a critical."""
    key = f"{title.strip().casefold()}|{day.isoformat()}".encode()
    return int.from_bytes(hashlib.sha256(key).digest()[:4], "big") % CRITICAL_ODDS == 0


def paid(rarity: Rarity, critical: bool) -> int:
    """Return the coin one finished task pays: its rarity's, doubled on a critical."""
    return coin_for(rarity) * (CRITICAL_MULTIPLIER if critical else 1)


def with_streak(coin: int, bonus_percent: int) -> int:
    """Return ``coin`` raised by a streak's ``bonus_percent``: any bonus adds at least 1."""
    return coin + math.ceil(coin * bonus_percent / 100)


def task_coin(done: Iterable[Done]) -> int:
    """Return the coin earned from tasks: once a day by title, with each one's streak bonus."""
    every = list(done)
    days: dict[int, set[date]] = {}
    for item in every:
        days.setdefault(item.task, set()).add(item.day)
    paid_for: set[tuple[str, date]] = set()
    total = 0
    for item in sorted(every, key=lambda item: (item.day, item.task)):
        key = (item.title.strip().casefold(), item.day)
        if key in paid_for:
            continue
        paid_for.add(key)
        coin = paid(item.rarity, is_critical(item.title, item.day))
        if item.day >= STREAK_COIN_FROM:
            coin = with_streak(coin, streak_bonus(run_ending(days[item.task], item.day)))
        total += coin
    return total
