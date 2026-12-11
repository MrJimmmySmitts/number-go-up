"""Coin: what finished tasks pay, to spend in the Town Square.

About one finished task in :data:`CRITICAL_ODDS` is a *critical* and pays double.
Which ones is worked out from the task's title and the day it was done, not drawn at
random, so every synced device agrees on the balance, and undoing and redoing a task
on the same day can't fish for one.
"""

from __future__ import annotations

import hashlib
import math
from collections.abc import Iterable
from datetime import date

from numbergoup.domain.rarity import Rarity

COIN_DIVISOR = 10
"""A task pays its rarity's XP divided by this, rounded up."""

CRITICAL_ODDS = 20
"""One finished task in this many, on average, is a critical."""

CRITICAL_MULTIPLIER = 2
"""What a critical multiplies a task's coin by."""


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


def task_coin(done: Iterable[tuple[Rarity, str, date]]) -> int:
    """Return the coin earned from tasks, given each one done: its rarity, title and day."""
    return sum(paid(rarity, is_critical(title, day)) for rarity, title, day in done)
