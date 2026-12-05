"""Snake's two variants, the classic and the levels, and making either (no toolkit).

Both UIs offer them as Snake's variants, the way Minesweeper offers its
difficulties, so each keeps its own best score. Snake's games noted before it had
variants were classic ones (:data:`numbergoup.games.arcade.scores.FIRST_VARIANT`).
"""

from __future__ import annotations

from numbergoup.games.arcade.player import Player
from numbergoup.games.arcade.variants import CLASSIC
from numbergoup.games.snake import Snake
from numbergoup.games.snake_levels.game import SnakeLevels
from numbergoup.games.snake_levels.stats import for_level

LEVELS = "levels"
MODES = ((CLASSIC, "Classic"), (LEVELS, "Levels"))
"""(key, name) for each variant, the classic first."""


def make(seed: int, variant: str, player: Player | None = None) -> Snake | SnakeLevels:
    """Return a new game of ``variant`` (the classic for anything but :data:`LEVELS`).

    ``player`` brings Hearth's level, which gives the snake its stats in Levels (the
    classic has none), and the cosmetics it's drawn in, in either.
    """
    player = player or Player()
    game = SnakeLevels(seed, for_level(player.level)) if variant == LEVELS else Snake(seed)
    game.worn = player.worn
    return game


def boxes_earned(game: Snake | SnakeLevels) -> int:
    """Return the prize boxes ``game`` has earned so far: one for each room cleared."""
    return game.level - 1 if isinstance(game, SnakeLevels) else 0
