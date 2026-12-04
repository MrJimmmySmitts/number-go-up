"""Snake on screen: plain cells on a grid (no art yet), and its spec for the shelf."""

from __future__ import annotations

from numbergoup.games.arcade.vector import Vec
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.snake import COLUMNS, ROWS, Snake
from numbergoup.ui_qt.arcade.sketch import Sketch
from numbergoup.ui_qt.arcade.spec import GameSpec
from numbergoup.ui_qt.style import mix

GAP = 0.08  # between a snake's cells, in cells
APPLE = 0.36  # the apple's radius, in cells


def draw(sketch: Sketch, game: Snake) -> None:
    """Draw the board, the apple and the snake (the head darker; red where it crashed)."""
    colours = sketch.colours
    sketch.frame(0, 0, COLUMNS, ROWS)
    shade = mix(colours.surface, colours.track, 0.5)
    for row in range(ROWS):
        for column in range(row % 2, COLUMNS, 2):  # a faint chequer to count cells by
            sketch.box(column, row, 1, 1, fill=shade)
    if game.apple is not None:
        x, y = game.apple
        sketch.circle(Vec(x + 0.5, y + 0.5), APPLE, fill=colours.red)
    body = mix(colours.primary, colours.surface, 0.25)
    for index, (x, y) in enumerate(reversed(game.body)):
        head = index == len(game.body) - 1
        fill = colours.primary if head else body
        sketch.box(x + GAP, y + GAP, 1 - 2 * GAP, 1 - 2 * GAP, fill=fill, radius=0.2)
    if game.crash is not None:
        if game.crash.into == "self":  # mark where it bit (a wall is off the board)
            x, y = game.crash.cell
            sketch.circle(Vec(x + 0.5, y + 0.5), 0.3, line=colours.red)
        hx, hy = game.head
        sketch.box(hx + GAP, hy + GAP, 1 - 2 * GAP, 1 - 2 * GAP, line=colours.red, radius=0.2)
    if game.won:
        sketch.text(COLUMNS / 2, ROWS / 2 - 2, "Every cell filled!", points=16, bold=True)


SPEC = GameSpec(
    Cabinet.SNAKE,
    lambda seed, _variant: Snake(seed),
    draw,
    "Arrow keys or WASD steer",
    ready="Press an arrow key to set off",
)
