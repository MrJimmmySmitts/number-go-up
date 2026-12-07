"""Task rarities: their XP and how long to hold to complete."""

from __future__ import annotations

from enum import Enum


class Rarity(str, Enum):
    """How hard or uncommon a task is, which sets its XP."""

    COMMON = "common"
    UNCOMMON = "uncommon"
    RARE = "rare"
    EPIC = "epic"
    LEGENDARY = "legendary"

    @property
    def label(self) -> str:
        """Return the name shown to the user."""
        return self.value.capitalize()

    @property
    def xp(self) -> int:
        """Return the XP a task of this rarity gives, before any streak bonus."""
        return _RARITY_XP[self]

    @property
    def hold_ms(self) -> int:
        """Return how long to hold a task to complete it; rarer is weightier."""
        return _RARITY_HOLD[self]

    @property
    def rank(self) -> int:
        """Return 0 for common up to 4 for legendary."""
        return list(Rarity).index(self)


_RARITY_XP = {
    Rarity.COMMON: 10,
    Rarity.UNCOMMON: 25,
    Rarity.RARE: 60,
    Rarity.EPIC: 150,
    Rarity.LEGENDARY: 400,
}


_RARITY_HOLD = {
    Rarity.COMMON: 200,
    Rarity.UNCOMMON: 280,
    Rarity.RARE: 350,
    Rarity.EPIC: 430,
    Rarity.LEGENDARY: 500,
}
