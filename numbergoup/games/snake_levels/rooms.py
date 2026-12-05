"""The levels' rooms: a board, a cast and a goal; the handmade ones (no toolkit).

A room's board is a map, one string per row, each character a cell: a space is
free, ``S`` is where the snake's head starts (heading right), ``T`` is a
treasure crate, and any other character is a
:class:`~numbergoup.games.snake_levels.things.Kind`'s. A row shorter than the
board is free to its end. The handmade rooms bring in the cast one thing at a
time, ending with the robot vacuum; after them, rooms are generated
(:mod:`numbergoup.games.snake_levels.generate`).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from numbergoup.games.snake import COLUMNS, ROWS
from numbergoup.games.snake_levels.things import Cell, Kind, Thing, treasure_crate

START = "S"
TREASURE = "T"


class Goal(Enum):
    """What clears a room: (key, what the player is told)."""

    APPLES = ("apples", "Eat {count} apples")
    ENEMIES = ("enemies", "Beat every enemy")
    DOOR = ("door", "Eat {count} apples, then reach the door")

    def __init__(self, key: str, wording: str) -> None:
        """Unpack the member's value into named attributes."""
        self.key = key
        self.wording = wording


@dataclass(frozen=True)
class Room:
    """One level's room: its name, map, goal, apples wanted and speed.

    ``apples`` is how many apples clear an :attr:`Goal.APPLES` room, or open a
    :attr:`Goal.DOOR` room's doors. ``steps`` is how many steps pass between
    the snake's moves (fewer is faster).
    """

    name: str
    board: tuple[str, ...]
    goal: Goal
    apples: int = 0
    steps: int = 14

    @property
    def aim(self) -> str:
        """Return what the player must do, in words."""
        return self.goal.wording.format(count=self.apples)


@dataclass(frozen=True)
class Layout:
    """A room's map read: where the snake starts and the things on the board."""

    start: Cell
    things: tuple[Thing, ...]


def read(room: Room) -> Layout:
    """Read ``room``'s map into where the snake starts and fresh things.

    Raises:
        ValueError: if the map is the wrong size, has a character that stands for
            nothing, or doesn't have exactly one start.
    """
    if len(room.board) != ROWS:
        raise ValueError(f"{room.name}: {len(room.board)} rows, not {ROWS}")
    starts: list[Cell] = []
    things: list[Thing] = []
    for y, row in enumerate(room.board):
        if len(row) > COLUMNS:
            raise ValueError(f"{room.name}: row {y} is longer than {COLUMNS}")
        for x, char in enumerate(row):
            if char == " ":
                continue
            if char == START:
                starts.append((x, y))
            elif char == TREASURE:
                things.append(treasure_crate((x, y)))
            elif (kind := Kind.from_char(char)) is not None:
                things.append(Thing(kind, (x, y)))
            else:
                raise ValueError(f"{room.name}: {char!r} at ({x}, {y}) stands for nothing")
    if len(starts) != 1:
        raise ValueError(f"{room.name}: {len(starts)} starts, not 1")
    return Layout(starts[0], tuple(things))


HANDMADE = (
    Room(
        "Crates",
        (
            "",
            "",
            "   c              c",
            "",
            "        c",
            "                    c",
            "",
            "    S          c",
            "",
            "",
            "   c       T",
            "",
            "                 c",
            "      c",
            "",
            "",
        ),
        Goal.APPLES,
        apples=8,
        steps=15,
    ),
    Room(
        "Dust bunnies",
        (
            "",
            "  .        b         .",
            "",
            "      c          .",
            "",
            "  .                  c",
            "            .",
            "    S                 b",
            "",
            "         .      c",
            "",
            "   b                .",
            "            T",
            "  c      .",
            "                   .",
            "",
        ),
        Goal.ENEMIES,
        steps=14,
    ),
    Room(
        "Stones",
        (
            "",
            "       #        #",
            "   ~   #   e    #",
            "       #        #    D",
            "       #        #",
            "       #        ~",
            "",
            "    S       c",
            "",
            "       ~        #",
            "       #        #",
            "       #   e    #",
            "       #        #   T",
            "       #   ~    #",
            "       #        #",
            "",
        ),
        Goal.DOOR,
        apples=6,
        steps=13,
    ),
    Room(
        "Moths and mice",
        (
            "",
            "   m                 m",
            "",
            "        c      c",
            "     #####",
            "                  ~",
            "",
            "    S         r",
            "",
            "   ~           #####",
            "",
            "        c      c",
            "                    T",
            "   r",
            "",
            "",
        ),
        Goal.APPLES,
        apples=10,
        steps=12,
    ),
    Room(
        "The robot vacuum",
        (
            "",
            "",
            "    c                c",
            "",
            "        ##    ##",
            "        #      #",
            "            V",
            "    S",
            "",
            "        #      #",
            "        ##    ##",
            "",
            "    c                c",
            "           T",
            "",
            "",
        ),
        Goal.ENEMIES,
        steps=12,
    ),
)
"""The handmade rooms, in order: each brings in a little more of the cast."""
