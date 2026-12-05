"""Snake drawn: plain cells on a grid (no art yet), in the cosmetics worn."""

from __future__ import annotations

from arcadekit.vector import Vec
from sketchkit.sketch import Sketch

from numbergoup.drawing.snake_look import draw_trail, look_of
from numbergoup.games.snake import COLUMNS, ROWS, Snake

GAP = 0.08  # between a snake's cells, in cells
APPLE = 0.36  # the apple's radius, in cells


def draw(sketch: Sketch, game: Snake) -> None:
    """Draw the board, the apple and the snake (the head darker; red where it crashed)."""
    look = look_of(game.worn, sketch.colours)
    sketch.frame(0, 0, COLUMNS, ROWS)
    for row in range(ROWS):
        for column in range(row % 2, COLUMNS, 2):  # a faint chequer to count cells by
            sketch.box(column, row, 1, 1, fill=look.board)
    if game.apple is not None:
        x, y = game.apple
        sketch.circle(Vec(x + 0.5, y + 0.5), APPLE, fill=look.apple)
    for index, (x, y) in enumerate(reversed(game.body)):
        head = index == len(game.body) - 1
        fill = look.head if head else look.body
        sketch.box(x + GAP, y + GAP, 1 - 2 * GAP, 1 - 2 * GAP, fill=fill, radius=0.2)
    if look.trail is not None:
        draw_trail(sketch, game.body, 0, look.trail)
    if game.crash is not None:
        if game.crash.into == "self":  # mark where it bit (a wall is off the board)
            x, y = game.crash.cell
            sketch.circle(Vec(x + 0.5, y + 0.5), 0.3, line=look.crash)
        hx, hy = game.head
        sketch.box(hx + GAP, hy + GAP, 1 - 2 * GAP, 1 - 2 * GAP, line=look.crash, radius=0.2)
    if game.won:
        sketch.text(COLUMNS / 2, ROWS / 2 - 2, "Every cell filled!", points=16, bold=True)
