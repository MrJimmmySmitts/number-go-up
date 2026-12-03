"""The hearth fire: Hearth's game, keeping the fire stoked (no toolkit).

Stoking tops the fire up: it then burns for :func:`burn_hours`, making
**warmth** at :func:`warmth_rate` an hour while it's lit. Stoke it again any
time to top it back up. When it goes out nothing is lost: it just stops making
warmth until the next stoke.

**Hearth level** makes the fire burn longer and give more warmth an hour.
Warmth pays for the Taproom's cosy upgrades (:mod:`numbergoup.games.upgrades`).

Its state is worked out from ledger entries (:mod:`numbergoup.games.ledger`):

* ``stoke`` - ``hours`` (how long the fire burns from then) and ``rate`` (warmth
  an hour), as they were at that Hearth level. Each stoke's fire burns until
  its hours run out or the next stoke (in the order every device agrees on),
  so two devices stoking at once never make the same warmth twice.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from numbergoup.games.ledger import Entry

GAME = "hearth"
STOKE = "stoke"

FIRST_BURN_HOURS = 4  # how long the fire burns at Hearth level 0
HEARTH_LEVELS_PER_HOUR = 3  # an hour longer every this many Hearth levels
MOST_BURN_HOURS = 12
FIRST_RATE = 1.0  # warmth an hour at Hearth level 0
RATE_PER_LEVEL = 0.1
MOST_RATE = 3.0


def burn_hours(hearth_level: int) -> int:
    """Return how many hours a freshly stoked fire burns at ``hearth_level``."""
    return min(MOST_BURN_HOURS, FIRST_BURN_HOURS + hearth_level // HEARTH_LEVELS_PER_HOUR)


def warmth_rate(hearth_level: int) -> float:
    """Return the warmth an hour a lit fire makes at ``hearth_level``."""
    return min(MOST_RATE, FIRST_RATE + RATE_PER_LEVEL * hearth_level)


@dataclass(frozen=True)
class Stoke:
    """The fire stoked: when, how long it burns from then, and its warmth an hour."""

    at: datetime
    hours: float
    rate: float

    @property
    def out_at(self) -> datetime:
        """Return when this stoke's fire goes out (if it isn't stoked again first)."""
        return self.at + timedelta(hours=self.hours)


@dataclass(frozen=True)
class Hearth:
    """The hearth fire as its ledger entries make it."""

    stokes: tuple[Stoke, ...] = ()

    @property
    def last(self) -> Stoke | None:
        """Return the latest stoke, if any."""
        return self.stokes[-1] if self.stokes else None

    def burning(self, now: datetime) -> bool:
        """Return whether the fire is lit at ``now``."""
        last = self.last
        return last is not None and last.at <= now < last.out_at

    def left(self, now: datetime) -> timedelta:
        """Return how long the fire burns from ``now`` (zero once it's out)."""
        last = self.last
        return max(last.out_at - now, timedelta(0)) if last is not None else timedelta(0)

    def warmth_made(self, now: datetime) -> int:
        """Return every bit of warmth made up to ``now``."""
        made = 0.0
        for index, stoke in enumerate(self.stokes):
            after = self.stokes[index + 1] if index + 1 < len(self.stokes) else None
            until = min(stoke.out_at, after.at if after is not None else now, now)
            hours = (until - stoke.at) / timedelta(hours=1)
            made += max(hours, 0.0) * stoke.rate
        return int(made)


def _number(data: dict[str, Any], key: str) -> float:
    value = data.get(key, 0)
    return float(value) if isinstance(value, int | float) and value > 0 else 0.0


def build(entries: list[Entry]) -> Hearth:
    """Work out the hearth fire from its ledger ``entries`` (any order, any device)."""
    stokes = [
        Stoke(
            entry.at,
            min(_number(entry.data, "hours"), MOST_BURN_HOURS),
            min(_number(entry.data, "rate"), MOST_RATE),
        )
        for entry in sorted((e for e in entries if e.game == GAME), key=lambda e: e.order)
        if entry.action == STOKE
    ]
    return Hearth(tuple(stokes))
