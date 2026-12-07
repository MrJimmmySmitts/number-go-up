"""Coin: what finished tasks pay, to spend in the Town Square."""

from __future__ import annotations

import math
from collections.abc import Mapping

from numbergoup.domain.rarity import Rarity

COIN_DIVISOR = 10
"""A task pays its rarity's XP divided by this, rounded up."""


def coin_for(rarity: Rarity) -> int:
    """Return the coin a task of ``rarity`` pays each time it's done."""
    return math.ceil(rarity.xp / COIN_DIVISOR)


def task_coin(done: Mapping[Rarity, int]) -> int:
    """Return the coin earned from tasks, given how many of each rarity were done."""
    return sum(coin_for(rarity) * count for rarity, count in done.items())
