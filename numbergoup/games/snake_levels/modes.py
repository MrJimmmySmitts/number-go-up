"""Snake's two variants, the classic and the levels, and making either (no toolkit).

Both UIs offer them as Snake's variants, the way Minesweeper offers its
difficulties, so each keeps its own best score. Snake's games noted before it had
variants were classic ones (:data:`numbergoup.games.arcade.scores.FIRST_VARIANT`).
"""

from __future__ import annotations

from numbergoup.games.snake import Snake
from numbergoup.games.snake_levels.game import SnakeLevels
from numbergoup.games.snake_levels.stats import SnakeStats

CLASSIC = "classic"
LEVELS = "levels"
MODES = ((CLASSIC, "Classic"), (LEVELS, "Levels"))
"""(key, name) for each variant, the classic first."""


def make(seed: int, variant: str, stats: SnakeStats | None = None) -> Snake | SnakeLevels:
    """Return a new game of ``variant`` (the classic for anything but :data:`LEVELS`)."""
    return SnakeLevels(seed, stats) if variant == LEVELS else Snake(seed)
