"""The Taproom: the Town Square's slow idle core (no toolkit).

The Taproom earns **takings** over real time: a few coin an hour, piling up to
:data:`CAP_HOURS` hours' worth and waiting there to be collected. Nothing is
ever lost: past the cap it simply stops filling.

* **Character level** sets the Town Square's :class:`Tier`, which multiplies the takings.

Its state is worked out from ledger entries (:mod:`numbergoup.games.ledger`):

* ``found`` - the Taproom opened (the earliest one counts);
* ``buy`` - a room bought, from older versions when rooms cost coin. It's ignored
  now, so the coin paid for rooms is back;
* ``upgrade`` - an upgrade bought (:mod:`numbergoup.games.upgrades`), with its
  ``price`` (only the first of each counts; upgrades no longer sold are ignored,
  so what was paid for them is back);
* ``collect`` - takings collected, with the ``rate`` and cap (``hours``) then.
  What each collection brought is worked out from the time since the one
  before it (in the order every device agrees on), so two devices collecting
  the same hours before they sync are paid once.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any

from numbergoup.games.ledger import Entry
from numbergoup.games.upgrades import Upgrade, extra_hours, extra_rate

GAME = "taproom"
FOUND = "found"
COLLECT = "collect"
UPGRADE = "upgrade"

CAP_HOURS = 8
BASE_RATE = 2.0  # coin an hour from the Taproom itself


class Tier(Enum):
    """How grand the Town Square is: (name, character level needed, takings multiplier)."""

    SHACK = ("Roadside shack", 1, 1.0)
    INN = ("Inn", 5, 1.5)
    HALL = ("Great hall", 12, 2.0)

    def __init__(self, label: str, level: int, multiplier: float) -> None:
        """Unpack the member's value into named attributes."""
        self.label = label
        self.level = level
        self.multiplier = multiplier

    @property
    def next(self) -> Tier | None:
        """Return the tier after this one, if any."""
        tiers = list(Tier)
        index = tiers.index(self)
        return tiers[index + 1] if index + 1 < len(tiers) else None


def tier_for(character_level: int) -> Tier:
    """Return the Town Square's tier at ``character_level``."""
    return max((tier for tier in Tier if character_level >= tier.level), key=lambda t: t.level)


def takings_rate(tier: Tier, upgrades: tuple[Upgrade, ...] = ()) -> float:
    """Return the coin an hour earned at ``tier``, with ``upgrades``."""
    return (BASE_RATE + extra_rate(upgrades)) * tier.multiplier


def takings(since: datetime, until: datetime, rate: float, cap_hours: float = CAP_HOURS) -> int:
    """Return the takings earned between two moments at ``rate``, up to ``cap_hours``' worth."""
    hours = (until - since) / timedelta(hours=1)
    return int(min(max(hours, 0.0), cap_hours) * rate)


@dataclass(frozen=True)
class Taproom:
    """The Taproom as its ledger entries make it."""

    founded: datetime | None
    spent: int  # coin spent on upgrades
    collected: int  # coin collected as takings
    last_collected: datetime | None
    upgrades: dict[Upgrade, datetime] = field(default_factory=dict)  # each bought, and when

    @property
    def cap_hours(self) -> int:
        """Return how many hours' takings can pile up."""
        return CAP_HOURS + extra_hours(self.upgrades)

    @property
    def filling_since(self) -> datetime | None:
        """Return when the takings waiting now started piling up."""
        return self.last_collected or self.founded

    def waiting(self, now: datetime, rate: float) -> int:
        """Return the takings waiting at ``now``."""
        since = self.filling_since
        return 0 if since is None else takings(since, now, rate, self.cap_hours)

    def full_at(self) -> datetime | None:
        """Return when the takings reach the cap (and stop filling)."""
        since = self.filling_since
        return None if since is None else since + timedelta(hours=self.cap_hours)


def _number(data: dict[str, Any], key: str) -> float:
    value = data.get(key, 0)
    return float(value) if isinstance(value, int | float) and value >= 0 else 0.0


def build(entries: list[Entry]) -> Taproom:
    """Work out the Taproom from its ledger ``entries`` (any order, any device)."""
    ordered = sorted((e for e in entries if e.game == GAME), key=lambda e: e.order)
    founded = next((e.at for e in ordered if e.action == FOUND), None)
    upgrades: dict[Upgrade, datetime] = {}
    spent = 0
    collected = 0
    last: datetime | None = None
    for entry in ordered:
        if entry.action == UPGRADE:
            upgrade = Upgrade.from_key(entry.data.get("upgrade"))
            if upgrade is not None and upgrade not in upgrades:
                upgrades[upgrade] = entry.at
                spent += int(_number(entry.data, "price"))
        elif entry.action == COLLECT:
            since = last or founded
            if since is not None:
                hours = _number(entry.data, "hours") or CAP_HOURS
                collected += takings(since, entry.at, _number(entry.data, "rate"), hours)
            last = entry.at
    return Taproom(founded, spent, collected, last, upgrades)
