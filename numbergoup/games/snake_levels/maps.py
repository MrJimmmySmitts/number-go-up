"""The open world's chunk maps: reading one, and the den the snake starts in (no toolkit).

A chunk's map is one string per row, each character a cell, as a room's is
(:mod:`numbergoup.games.snake_levels.rooms`): a space is free, ``S`` is where the
snake's head starts (heading right), ``T`` a treasure crate, ``a`` an apple, and
any other character a :class:`~numbergoup.games.snake_levels.things.Kind`'s. A
row shorter than the chunk is free to its end.
"""

from __future__ import annotations

from dataclasses import dataclass

from numbergoup.games.snake_levels.rooms import START, TREASURE
from numbergoup.games.snake_levels.things import Cell, Kind, Thing, treasure_crate

SIZE = 16
"""A chunk's cells across and down."""
APPLE = "a"


@dataclass(frozen=True)
class MapRead:
    """A chunk's map read, in the world's cells: its things, its food and the start (if any)."""

    things: tuple[Thing, ...]
    food: frozenset[Cell]
    start: Cell | None


def read_map(rows: tuple[str, ...], origin: Cell) -> MapRead:
    """Read a chunk's map whose top left cell is ``origin`` in the world.

    Raises:
        ValueError: if the map is the wrong size, has a character that stands for
            nothing, or more than one start.
    """
    if len(rows) != SIZE:
        raise ValueError(f"{len(rows)} rows, not {SIZE}")
    left, top = origin
    starts: list[Cell] = []
    things: list[Thing] = []
    food: set[Cell] = set()
    for y, row in enumerate(rows):
        if len(row) > SIZE:
            raise ValueError(f"row {y} is longer than {SIZE}")
        for x, char in enumerate(row):
            cell = (left + x, top + y)
            if char == " ":
                continue
            if char == START:
                starts.append(cell)
            elif char == APPLE:
                food.add(cell)
            elif char == TREASURE:
                things.append(treasure_crate(cell))
            elif (kind := Kind.from_char(char)) is not None:
                things.append(Thing(kind, cell))
            else:
                raise ValueError(f"{char!r} at ({x}, {y}) stands for nothing")
    if len(starts) > 1:
        raise ValueError(f"{len(starts)} starts, not 1")
    return MapRead(tuple(things), frozenset(food), starts[0] if starts else None)


DEN: tuple[str, ...] = (
    "",
    "",
    "   c        a",
    "",
    "      a",
    "            .",
    "  a",
    "",
    "       S    a",
    "",
    "   .",
    "        c",
    "  a         a",
    "",
    "",
    "",
)
"""The den: the calm chunk every run starts in, with a few apples and no enemies."""
