"""Minesweeper drawn: plain squares, numbers, flags and mines (no art yet)."""

from __future__ import annotations

from numbergoup.drawing.sketch import Sketch
from numbergoup.games.arcade.vector import Vec
from numbergoup.games.mines import Cell, Mines
from numbergoup.palette import Palette, mix

GAP = 0.06  # between squares, in squares
FLAG = "⚑"
WRONG = "✕"
TEXT = 0.6  # the numbers' height, in squares
BORDER = 0.75  # round the map, in squares


def number_colour(count: int, colours: Palette) -> str:
    """Return the colour of a number, each its own as in the original (1 blue, 2 green, ...)."""
    shades = {
        1: colours.primary,
        2: colours.green,
        3: colours.red,
        4: colours.purple,
        5: colours.amber,
        6: mix(colours.green, colours.primary, 0.5),
        7: colours.text,
        8: colours.muted,
    }
    return shades.get(count, colours.text)


def _square(sketch: Sketch, cell: Cell, fill: str, line: str | None = None) -> None:
    x, y = cell
    sketch.box(x + GAP, y + GAP, 1 - 2 * GAP, 1 - 2 * GAP, fill=fill, line=line, radius=0.12)


def draw(sketch: Sketch, game: Mines) -> None:
    """Draw the field: covered squares raised, uncovered ones flat with their numbers."""
    colours = sketch.colours
    size = sketch.points(TEXT)
    sketch.frame(0, 0, game.width, game.height)
    covered = mix(colours.track, colours.border, 0.5)
    lost = game.over and not game.won
    for cell in game.cells():
        x, y = cell
        middle = (x + 0.5, y + 0.5)
        if cell in game.uncovered:
            _square(sketch, cell, colours.surface)
            count = game.count(cell)
            if count:
                colour = number_colour(count, colours)
                sketch.text(*middle, str(count), colour=colour, points=size, bold=True)
        elif lost and cell in game.mines and cell not in game.flags:
            fill = colours.red if cell == game.blown else colours.surface
            _square(sketch, cell, fill)
            ink = colours.on_primary if cell == game.blown else colours.text
            sketch.circle(Vec(*middle), 0.22, fill=ink)
        else:
            _square(sketch, cell, covered, colours.border)
            if cell in game.flags:
                wrong = lost and cell not in game.mines
                mark = WRONG if wrong else FLAG
                sketch.text(*middle, mark, colour=colours.red, points=size, bold=True)


def overview(sketch: Sketch, game: Mines, seen: tuple[float, float, float, float]) -> None:
    """Draw a map of the whole field, the part in view (left, top, width, height) outlined.

    Covered squares are grey, uncovered ones plain and flags red; the sketch's
    units are squares, so it's drawn as small as the sketch is scaled. Squares
    side by side in a row with the same colour are drawn as one box (too small
    to see the gaps between them anyway), so it's a few dozen boxes, not hundreds.
    """
    colours = sketch.colours
    sketch.box(-BORDER, -BORDER, game.width + 2 * BORDER, game.height + 2 * BORDER,
               line=colours.faint, fill=colours.border, radius=BORDER)  # fmt: skip
    covered = colours.faint  # (darker than on the field, so the plain squares stand out)
    for row in range(game.level.rows):
        start, fill = 0, ""
        for column in range(game.level.columns + 1):
            here = _map_colour(game, (column, row), colours, covered)
            if here != fill:
                if fill:
                    sketch.box(start + GAP, row + GAP, column - start - 2 * GAP, 1 - 2 * GAP,
                               fill=fill)  # fmt: skip
                start, fill = column, here
    left, top, width, height = seen
    sketch.box(left, top, width, height, line=colours.primary)


def _map_colour(game: Mines, cell: Cell, colours: Palette, covered: str) -> str:
    """Return a square's colour on the map ("" past the end of the row)."""
    if cell[0] >= game.level.columns:
        return ""
    if cell in game.flags:
        return colours.red
    if cell in game.uncovered:
        return colours.surface
    return covered


def mines_left(game: Mines) -> int:
    """Return the mines not yet flagged (the counter)."""
    return game.mines_left
