"""Snake's spec for the shelf (its drawing is shared: :mod:`numbergoup.drawing.snake`)."""

from __future__ import annotations

from numbergoup.drawing.snake import draw
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.snake import Snake
from numbergoup.ui_qt.arcade.spec import GameSpec

SPEC = GameSpec(
    Cabinet.SNAKE,
    lambda seed, _variant: Snake(seed),
    draw,
    "Arrow keys or WASD steer",
    ready="Press an arrow key to set off",
)
