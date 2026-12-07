"""Snake's spec: the open world and the classic (rules and drawing from the app's own)."""

from __future__ import annotations

from arcadeshell.spec import GameSpec

from numbergoup.drawing.snake_levels import draw_snake
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.snake_levels.modes import MODES, boxes_earned, make
from numbergoup.shelf.named import named

SPEC = GameSpec(
    **named(Cabinet.SNAKE),
    make=make,
    draw=draw_snake,
    ready="Press an arrow key to set off",
    variants=MODES,
    prizes=boxes_earned,
    controls="Arrow keys or WASD steer. In Explore, running into something costs a cell:"
    " turn away, or keep going to bash it. A chilli, thimble or cheese helps for a few"
    " seconds. Keys open locked doors and chests",
    touch_help=(
        "Tap the arrows under the board to steer.",
        "Tap the board, or an arrow, to set off.",
        "Explore: the world has no edge, and gets harder each ring further out. Your length"
        " is your health: running into something costs a cell; turn away, or keep going to"
        " bash it. Apples don't grow back, so keep moving.",
        "Pickups last a few seconds: a chilli makes bumps free and your bite hotter, a"
        " thimble blocks the next bites, and cheese keeps mice and moths away.",
        "Landmarks further out hide a chest: find the keys to open their doors and the"
        " chest, for a prize box.",
        "Classic: eat apples to grow, and don't hit the walls or yourself. It speeds up as it"
        " grows.",
        "Once it's over, tap the board to play again.",
    ),
    touch_ready="Tap, or an arrow, to set off",
    taps=True,
    pad=True,
    restarts=True,
    new_label="Reset",
)
