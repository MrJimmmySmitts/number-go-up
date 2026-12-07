"""Snake's spec for the shelf: the open world and the classic (drawn by numbergoup.drawing)."""

from __future__ import annotations

from numbergoup.drawing.snake_levels import draw_snake
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.snake_levels.modes import MODES, boxes_earned, make
from numbergoup.ui_qt.arcade.spec import GameSpec

SPEC = GameSpec(
    Cabinet.SNAKE,
    make,
    draw_snake,
    "Arrow keys or WASD steer. In Explore, running into something costs a cell:"
    " turn away, or keep going to bash it. A chilli, thimble or cheese helps for a few"
    " seconds. Keys open locked doors and chests",
    ready="Press an arrow key to set off",
    variants=MODES,
    prizes=boxes_earned,
)
