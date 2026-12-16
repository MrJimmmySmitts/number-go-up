"""One-off rewards: XP and coin for breaking a record or finding a secret.

Each reward is kept as it's earned, as an entry in the ledger (:data:`GAME`), so it
syncs like a game's entries and is never worked out again from history. It's named by
a key that says what it was for: two entries with the same key (two devices that found
the same secret before syncing) pay once. The XP goes to the character, not to a stat.

A record pays once a day: today's best passes yesterday's once, but could pass it again
after an undo. A longest streak is longer every day it goes on, so it pays only as it
reaches a streak tier's days (:data:`~numbergoup.domain.streaks.STREAK_TIERS`).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from numbergoup.domain.streaks import STREAK_TIERS

GAME = "rewards"
"""The ledger's name for the rewards' entries."""
REWARD = "reward"
"""Their action."""

RECORD_XP = 50
RECORD_COIN = 10
SECRET_XP = 100
SECRET_COIN = 25

MAX_KEY = 200
"""The longest key an entry may have (a longer one, from another device, is ignored)."""
MAX_AMOUNT = 10_000
"""The most XP or coin one entry may pay (more, from another device, is ignored)."""

_TIER_DAYS = frozenset(least for least, _percent in STREAK_TIERS)


@dataclass(frozen=True)
class Reward:
    """XP and coin paid once for what its key names."""

    key: str
    xp: int
    coin: int

    def data(self) -> dict[str, object]:
        """Return the reward as its ledger entry's data."""
        return {"key": self.key, "xp": self.xp, "coin": self.coin}

    @classmethod
    def from_data(cls, data: dict[str, object]) -> Reward | None:
        """Return the reward in a ledger entry's ``data``, or ``None`` if it isn't one."""
        key, xp, coin = data.get("key"), data.get("xp"), data.get("coin")
        if not isinstance(key, str) or not key or len(key) > MAX_KEY:
            return None
        xp_paid, coin_paid = _amount(xp), _amount(coin)
        if xp_paid is None or coin_paid is None:
            return None
        return cls(key, xp_paid, coin_paid)


def _amount(value: object) -> int | None:
    """Return ``value`` if it's a whole number of XP or coin an entry may pay, else ``None``."""
    if isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= MAX_AMOUNT:
        return value
    return None


def record_reward(name: str, value: int, day: date, *, streak: bool) -> Reward | None:
    """Return the reward for breaking the record ``name`` with ``value`` on ``day``.

    A ``streak`` record (a longest streak) pays only at a tier's days; ``None`` between.
    """
    if streak:
        if value not in _TIER_DAYS:
            return None
        return Reward(f"record|{name}|{value}", RECORD_XP, RECORD_COIN)
    return Reward(f"record|{name}|{day.isoformat()}", RECORD_XP, RECORD_COIN)


def secret_reward(key: str) -> Reward:
    """Return the reward for finding the secret ``key``."""
    return Reward(f"secret|{key}", SECRET_XP, SECRET_COIN)


def unique(rewards: Iterable[Reward]) -> list[Reward]:
    """Return ``rewards`` (in the ledger's order) with each key's first only."""
    seen: set[str] = set()
    kept = []
    for reward in rewards:
        if reward.key not in seen:
            seen.add(reward.key)
            kept.append(reward)
    return kept
