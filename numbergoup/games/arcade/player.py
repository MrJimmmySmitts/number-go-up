"""What the player brings to a game: the level of its stat, and what's worn in it (no toolkit).

A game is made from a seed, a variant and a :class:`Player`. Snake's levels take
the snake's stats from the level (Hearth's); a game with cosmetics is drawn in
what's worn. The other games don't use either yet.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from numbergoup.games.prizes.catalogue import Cosmetic, Slot


@dataclass(frozen=True)
class Player:
    """The level of the game's stat, and the cosmetics worn in the game, by slot."""

    level: int = 1
    worn: Mapping[Slot, Cosmetic] = field(default_factory=dict)
