"""The Taproom: the Tavern's slow idle core (no toolkit).

The Taproom earns **takings** over real time: a few coin an hour, piling up to
:data:`CAP_HOURS` hours' worth and waiting there to be collected. Nothing is
ever lost: past the cap it simply stops filling.

* **Rooms** are bought with coin. Each raises the takings and (as the games
  arrive) opens its stat's game.
* **Hearth level** sets how many rooms the Tavern has space for.
* **Character level** sets the Tavern's :class:`Tier`, which multiplies the takings.

Its state is worked out from ledger entries (:mod:`numbergoup.games.ledger`):

* ``found`` - the Taproom opened (the earliest one counts);
* ``buy`` - a room bought, with its ``price`` (only the first buy of a room counts);
* ``upgrade`` - an upgrade bought (:mod:`numbergoup.games.upgrades`), with its
  ``price``, ``fittings`` and ``blueprints`` (only the first of each counts);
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

from numbergoup.domain.skills import Skill
from numbergoup.games.ledger import Entry
from numbergoup.games.upgrades import Upgrade, extra_hours, extra_rate

GAME = "taproom"
FOUND = "found"
BUY = "buy"
COLLECT = "collect"
UPGRADE = "upgrade"

CAP_HOURS = 8
BASE_RATE = 2.0  # coin an hour from the Taproom itself
ROOM_RATE = 1.0  # coin an hour more for each room
HEARTH_LEVELS_PER_ROOM = 4  # one more room's space every this many Hearth levels


class Room(Enum):
    """A room the Tavern can build: (key, name, stat, price, what it's for)."""

    GARDEN = ("garden", "Garden", Skill.VIGOUR, 40, "Grow herbs and crops while you're away.")
    FORGE = ("forge", "Forge", Skill.MIGHT, 100, "Strike while the iron's hot to make fittings.")
    LIBRARY = ("library", "Library", Skill.WITS, 180, "Solve puzzles to earn blueprints.")
    OBSERVATORY = (
        "observatory",
        "Observatory",
        Skill.SPIRIT,
        280,
        "Join the stars into constellations, at your own pace.",
    )
    BOARD = (
        "board",
        "Adventurers' board",
        Skill.KINSHIP,
        400,
        "Send patrons on expeditions; they come back with loot and stories.",
    )

    def __init__(self, key: str, label: str, stat: Skill, price: int, blurb: str) -> None:
        """Unpack the member's value into named attributes."""
        self.key = key
        self.label = label
        self.stat = stat
        self.price = price
        self.blurb = blurb

    @classmethod
    def from_key(cls, key: object) -> Room | None:
        """Return the room stored as ``key``, or ``None``."""
        return next((room for room in cls if room.key == key), None)


class Tier(Enum):
    """How grand the Tavern is: (name, character level needed, takings multiplier)."""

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
    """Return the Tavern's tier at ``character_level``."""
    return max((tier for tier in Tier if character_level >= tier.level), key=lambda t: t.level)


def room_space(hearth_level: int) -> int:
    """Return how many rooms the Tavern has space for at ``hearth_level``."""
    return min(len(Room), 1 + hearth_level // HEARTH_LEVELS_PER_ROOM)


def hearth_level_for_space(rooms: int) -> int:
    """Return the Hearth level that gives space for ``rooms`` rooms."""
    return max(0, (rooms - 1) * HEARTH_LEVELS_PER_ROOM)


def takings_rate(rooms: int, tier: Tier, upgrades: tuple[Upgrade, ...] = ()) -> float:
    """Return the coin an hour earned with ``rooms`` rooms and ``upgrades`` at ``tier``."""
    return (BASE_RATE + ROOM_RATE * rooms + extra_rate(upgrades)) * tier.multiplier


def takings(since: datetime, until: datetime, rate: float, cap_hours: float = CAP_HOURS) -> int:
    """Return the takings earned between two moments at ``rate``, up to ``cap_hours``' worth."""
    hours = (until - since) / timedelta(hours=1)
    return int(min(max(hours, 0.0), cap_hours) * rate)


@dataclass(frozen=True)
class Taproom:
    """The Taproom as its ledger entries make it."""

    founded: datetime | None
    rooms: dict[Room, datetime]  # each room built, and when
    spent: int  # coin spent on rooms and upgrades
    collected: int  # coin collected as takings
    last_collected: datetime | None
    upgrades: dict[Upgrade, datetime] = field(default_factory=dict)  # each bought, and when
    fittings_spent: int = 0
    blueprints_spent: int = 0

    @property
    def cap_hours(self) -> int:
        """Return how many hours' takings can pile up."""
        return CAP_HOURS + extra_hours(self.upgrades)

    @property
    def filling_since(self) -> datetime | None:
        """Return when the takings waiting now started piling up."""
        return self.last_collected or self.founded

    def waiting(self, now: datetime, rate: float) -> int:
        """Return the takings waiting to be collected at ``now``."""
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
    rooms: dict[Room, datetime] = {}
    upgrades: dict[Upgrade, datetime] = {}
    spent = 0
    fittings = 0
    blueprints = 0
    collected = 0
    last: datetime | None = None
    for entry in ordered:
        if entry.action == BUY:
            room = Room.from_key(entry.data.get("room"))
            if room is not None and room not in rooms:
                rooms[room] = entry.at
                spent += int(_number(entry.data, "price"))
        elif entry.action == UPGRADE:
            upgrade = Upgrade.from_key(entry.data.get("upgrade"))
            if upgrade is not None and upgrade not in upgrades:
                upgrades[upgrade] = entry.at
                spent += int(_number(entry.data, "price"))
                fittings += int(_number(entry.data, "fittings"))
                blueprints += int(_number(entry.data, "blueprints"))
        elif entry.action == COLLECT:
            since = last or founded
            if since is not None:
                hours = _number(entry.data, "hours") or CAP_HOURS
                collected += takings(since, entry.at, _number(entry.data, "rate"), hours)
            last = entry.at
    return Taproom(founded, rooms, spent, collected, last, upgrades, fittings, blueprints)


def why_not_buy(taproom: Taproom, room: Room, coin: int, hearth_level: int) -> str | None:
    """Return why ``room`` can't be bought now, or ``None`` if it can."""
    if room in taproom.rooms:
        return f"The {room.label} is already built."
    if len(taproom.rooms) >= room_space(hearth_level):
        needed = hearth_level_for_space(len(taproom.rooms) + 1)
        return f"No space for another room yet: reach Hearth level {needed}."
    if coin < room.price:
        return f"The {room.label} costs {room.price} coin; you have {max(coin, 0)}."
    return None
