"""The Taproom's upgrades: bought once each, with coin (no toolkit).

Each upgrade raises the takings an hour or lets them pile up for longer. They're
stored as ``upgrade`` entries in the Taproom's ledger
(:mod:`numbergoup.games.taproom`). The games will add upgrades of their own
once they're linked to the Taproom (see ``docs/tavern-games.md``).
"""

from __future__ import annotations

from collections.abc import Iterable
from enum import Enum


class Upgrade(Enum):
    """An upgrade: (key, name, price in coin, coin an hour it adds, cap hours it adds, blurb)."""

    BARRELS = ("barrels", "Oak barrels", 60, 1.0, 0, "+1 coin an hour.")
    CELLAR = ("cellar", "Deep cellar", 120, 0.0, 4, "Takings pile up for 4 more hours.")
    TAPS = ("taps", "Brass taps", 180, 2.0, 0, "+2 coin an hour.")
    LANTERNS = ("lanterns", "Iron lanterns", 300, 3.0, 0, "+3 coin an hour.")

    def __init__(  # noqa: PLR0917 - an Enum member's value arrives as positional arguments
        self, key: str, label: str, price: int, rate: float, hours: int, blurb: str
    ) -> None:
        """Unpack the member's value into named attributes."""
        self.key = key
        self.label = label
        self.price = price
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


def why_not_upgrade(upgrade: Upgrade, bought: Iterable[Upgrade], coin: int) -> str | None:
    """Return why ``upgrade`` can't be bought now, or ``None`` if it can."""
    if upgrade in set(bought):
        return "Already fitted."
    if coin < upgrade.price:
        return f"Costs {upgrade.price} coin; you have {max(coin, 0)}."
    return None
