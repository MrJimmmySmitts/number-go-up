"""Brick Breaker's two variants, the forge and the classic, and making either (no toolkit).

The forge is Brick Breaker's game: first, and what's picked until another is.
The classic stays beside it as a separate mode. Both UIs offer them as Brick
Breaker's variants, so each keeps its own best; Brick Breaker's games noted
before it had variants were classic ones
(:data:`numbergoup.games.arcade.scores.FIRST_VARIANT`).
"""

from __future__ import annotations

from numbergoup.games.arcade.player import Player
from numbergoup.games.arcade.variants import CLASSIC
from numbergoup.games.bricks import Bricks
from numbergoup.games.forge.blade import Grade
from numbergoup.games.forge.game import Forge
from numbergoup.games.forge.stats import for_level

FORGE = "forge"
MODES = ((FORGE, "Forge"), (CLASSIC, "Classic"))
"""(key, name) for each variant, the forge first."""


def make(seed: int, variant: str, player: Player | None = None) -> Bricks | Forge:
    """Return a new game of ``variant`` (the forge for anything but :data:`CLASSIC`).

    ``player`` brings the character's level, which gives the smith its stats at the forge
    (the classic has none), and the cosmetics it's drawn in, in either.
    """
    player = player or Player()
    game = Bricks(seed) if variant == CLASSIC else Forge(seed, for_level(player.level))
    game.worn = player.worn
    return game


def boxes_earned(game: Bricks | Forge) -> int:
    """Return the prize boxes ``game`` has earned so far: one for each blade Fine or better."""
    if not isinstance(game, Forge):
        return 0
    return sum(1 for grade in game.blades if grade.least >= Grade.FINE.least)
