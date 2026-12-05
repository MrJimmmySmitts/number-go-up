"""Snake's two variants, the classic and the levels, and making either (no toolkit).

Both UIs offer them as Snake's variants, the way Minesweeper offers its
difficulties, so each keeps its own best score. Snake's games noted before it had
variants were classic ones (:data:`numbergoup.games.arcade.scores.FIRST_VARIANT`).
"""

from __future__ import annotations

from numbergoup.games.snake import Snake
from numbergoup.games.snake_levels.game import SnakeLevels
from numbergoup.games.snake_levels.stats import for_level

CLASSIC = "classic"
LEVELS = "levels"
MODES = ((CLASSIC, "Classic"), (LEVELS, "Levels"))
"""(key, name) for each variant, the classic first."""


def make(seed: int, variant: str, level: int = 1) -> Snake | SnakeLevels:
    """Return a new game of ``variant`` (the classic for anything but :data:`LEVELS`).

    ``level`` is Hearth's: it gives the snake its stats in Levels (the classic has none).
    """
    return SnakeLevels(seed, for_level(level)) if variant == LEVELS else Snake(seed)
