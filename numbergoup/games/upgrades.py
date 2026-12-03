"""The Taproom's upgrades: bought once each, with coin and the games' materials (no toolkit).

Fittings come from the Forge (:mod:`numbergoup.games.forge`), blueprints from
the Library (:mod:`numbergoup.games.library`), trophies from the Adventurers'
board (:mod:`numbergoup.games.adventurers`) and warmth from the hearth fire
(:mod:`numbergoup.games.hearth`). Each upgrade raises the takings an
hour or lets them pile up for longer. They're stored as ``upgrade`` entries in
the Taproom's ledger (:mod:`numbergoup.games.taproom`).
"""

from __future__ import annotations

from collections.abc import Iterable
from enum import Enum


class Upgrade(Enum):
    """An upgrade: (key, name, then its price and what it adds, then a blurb).

    The price is coin, fittings, blueprints, trophies and warmth. The next two are what it
    adds: coin an hour to the takings, and hours to their cap.
    """

    BARRELS = ("barrels", "Oak barrels", 60, 4, 0, 0, 0, 1.0, 0, "+1 coin an hour.")
    CELLAR = (
        "cellar",
        "Deep cellar",
        120,
        8,
        0,
        0,
        0,
        0.0,
        4,
        "Takings pile up for 4 more hours.",
    )
    TAPS = ("taps", "Brass taps", 180, 12, 0, 0, 0, 2.0, 0, "+2 coin an hour.")
    LANTERNS = ("lanterns", "Iron lanterns", 300, 24, 0, 0, 0, 3.0, 0, "+3 coin an hour.")
    SIGN = ("sign", "Painted sign", 150, 6, 3, 0, 0, 2.0, 0, "+2 coin an hour.")
    SNUG = ("snug", "Fireside snug", 240, 10, 6, 0, 0, 0.0, 4, "Takings pile up for 4 more hours.")
    BREWHOUSE = ("brewhouse", "Brewhouse", 450, 30, 12, 0, 0, 5.0, 0, "+5 coin an hour.")
    TROPHY_WALL = ("trophy_wall", "Trophy wall", 200, 8, 0, 4, 0, 3.0, 0, "+3 coin an hour.")
    GUEST_ROOMS = (
        "guest_rooms", "Guest rooms", 320, 12, 4, 8, 0, 0.0, 4, "Takings pile up for 4 more hours."
    )  # fmt: skip
    MINSTREL = ("minstrel", "Minstrel's corner", 500, 20, 8, 15, 0, 6.0, 0, "+6 coin an hour.")
    RUGS = ("rugs", "Warm rugs", 120, 4, 0, 0, 12, 2.0, 0, "+2 coin an hour.")
    GREAT_HEARTH = (
        "great_hearth", "Great hearth", 260, 10, 4, 0, 30, 0.0, 4,
        "Takings pile up for 4 more hours.",
    )  # fmt: skip
    INGLENOOK = ("inglenook", "Inglenook", 420, 16, 6, 6, 60, 5.0, 0, "+5 coin an hour.")

    def __init__(  # noqa: PLR0917 - an Enum member's value arrives as positional arguments
        self,
        key: str,
        label: str,
        price: int,
        fittings: int,
        blueprints: int,
        trophies: int,
        warmth: int,
        rate: float,
        hours: int,
        blurb: str,
    ) -> None:
        """Unpack the member's value into named attributes."""
        self.key = key
        self.label = label
        self.price = price
        self.fittings = fittings
        self.blueprints = blueprints
        self.trophies = trophies
        self.warmth = warmth
        self.rate = rate
        self.hours = hours
        self.blurb = blurb

    @classmethod
    def from_key(cls, key: object) -> Upgrade | None:
        """Return the upgrade stored as ``key``, or ``None``."""
        return next((upgrade for upgrade in cls if upgrade.key == key), None)


def extra_rate(upgrades: Iterable[Upgrade]) -> float:
    """Return the coin an hour ``upgrades`` add (before the tier's multiplier)."""
    return sum(upgrade.rate for upgrade in upgrades)


def extra_hours(upgrades: Iterable[Upgrade]) -> int:
    """Return the hours ``upgrades`` add to the takings' cap."""
    return sum(upgrade.hours for upgrade in upgrades)


def why_not_upgrade(
    upgrade: Upgrade,
    bought: Iterable[Upgrade],
    coin: int,
    fittings: int,
    *,
    blueprints: int = 0,
    trophies: int = 0,
    warmth: int = 0,
) -> str | None:
    """Return why ``upgrade`` can't be bought now, or ``None`` if it can."""
    if upgrade in set(bought):
        return "Already fitted."
    if fittings < upgrade.fittings:
        return f"Needs {upgrade.fittings} fittings from the Forge; you have {max(fittings, 0)}."
    if blueprints < upgrade.blueprints:
        return (
            f"Needs {upgrade.blueprints} blueprints from the Library;"
            f" you have {max(blueprints, 0)}."
        )
    if trophies < upgrade.trophies:
        return (
            f"Needs {upgrade.trophies} trophies from the Adventurers' board;"
            f" you have {max(trophies, 0)}."
        )
    if warmth < upgrade.warmth:
        return f"Needs {upgrade.warmth} warmth from the hearth fire; you have {max(warmth, 0)}."
    if coin < upgrade.price:
        return f"Costs {upgrade.price} coin; you have {max(coin, 0)}."
    return None
