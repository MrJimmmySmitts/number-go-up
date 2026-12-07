"""Snake's two variants, the open world and the classic, and making either (no toolkit).

Both UIs offer them as Snake's variants, the way Minesweeper offers its
difficulties, so each keeps its own best score. The open world comes first, so
it's what's played until another is picked. It keeps the key the levels had, so
their bests count as its own; Snake's games noted before it had variants were
classic ones (:data:`numbergoup.games.arcade.scores.FIRST_VARIANT`).
"""

from __future__ import annotations

from numbergoup.games.arcade.player import Player
from numbergoup.games.arcade.variants import CLASSIC
from numbergoup.games.snake import Snake
from numbergoup.games.snake_levels.roam import Roam
from numbergoup.games.snake_levels.stats import for_level

EXPLORE = "levels"  # the levels' key, so their bests carry over
MODES = ((EXPLORE, "Explore"), (CLASSIC, "Classic"))
"""(key, name) for each variant, the open world first."""


def make(seed: int, variant: str, player: Player | None = None) -> Snake | Roam:
    """Return a new game of ``variant`` (the open world for anything but the classic's key).

    ``player`` brings the character's level, which gives the snake its stats in the open
    world (the classic has none), and the cosmetics it's drawn in, in either.
    """
    player = player or Player()
    game = Snake(seed) if variant == CLASSIC else Roam(seed, for_level(player.level))
    game.worn = player.worn
    return game


def boxes_earned(game: Snake | Roam) -> int:
    """Return the prize boxes ``game`` has earned so far: one a new ring, one a chest opened."""
    return game.furthest + game.chests if isinstance(game, Roam) else 0
