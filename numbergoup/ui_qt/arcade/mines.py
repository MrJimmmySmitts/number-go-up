"""Minesweeper on screen: plain squares, numbers, flags and mines (no art yet), and its spec."""

from __future__ import annotations

from numbergoup.games.arcade.vector import Vec
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.mines import Cell, Level, Mines
from numbergoup.palette import Palette
from numbergoup.ui_qt.arcade.sketch import Sketch
from numbergoup.ui_qt.arcade.spec import GameSpec
from numbergoup.ui_qt.style import mix

GAP = 0.06  # between squares, in squares
FLAG = "⚑"
WRONG = "✕"
TEXT = 0.6  # the numbers' height, in squares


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


def make(seed: int, variant: str) -> Mines:
    """Return a new game at the difficulty ``variant``."""
    return Mines(seed, Level.from_key(variant))


def mines_left(game: Mines) -> int:
    """Return the mines not yet flagged (the counter)."""
    return game.mines_left


SPEC = GameSpec(
    Cabinet.MINES,
    make,
    draw,
    "Click to uncover  ·  right-click to flag  ·  click a number to clear round it",
    ready="",
    variants=tuple((level.key, level.label) for level in Level),
    counter="MINES LEFT",
    shown=mines_left,
    over_banner=False,
)
