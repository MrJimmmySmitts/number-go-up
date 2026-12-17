"""What the player brings to a game: the character's level, what's worn, what's been won.

A game is made from a seed, a variant and a :class:`Player`. Snake's open world
and the Forge grow with the level, and Magical Locks opens each bigger size once
the one before it has been won enough times (a size won before stays open); a game
with cosmetics is drawn in what's worn. The other games don't use them yet. (No toolkit.)
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from numbergoup.games.prizes.catalogue import Cosmetic, Slot


@dataclass(frozen=True)
class Player:
    """The character's level, the cosmetics worn in the game (by slot), its wins by variant."""

    level: int = 1
    worn: Mapping[Slot, Cosmetic] = field(default_factory=dict)
    wins: Mapping[str, int] = field(default_factory=dict)
