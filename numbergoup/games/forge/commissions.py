"""The forge's commissions: each wall is an order, with its own layout (no toolkit).

A commission's wall is a map, one string per row from the top, each character a
block: a space is empty, and any other character is a
:class:`~numbergoup.games.forge.blocks.Kind`'s (``i`` plain iron, ``o`` pure ore,
``C`` carbon, ``s`` slag, ``x`` a crack, ``r`` rust, ``#`` anvil stone). A row
shorter than the field is empty to its end. The handmade commissions bring in
the cast one kind at a time; after them, walls are generated
(:mod:`numbergoup.games.forge.generate`).
"""

from __future__ import annotations

from dataclasses import dataclass

from numbergoup.games.brick_court import COLUMNS, Brick
from numbergoup.games.forge.blocks import Block, Kind

MOST_ROWS = 10  # a wall's deepest, leaving room to play under it
EMPTY = " "


@dataclass(frozen=True)
class Commission:
    """One wall: its name (what was ordered) and its map."""

    name: str
    wall: tuple[str, ...]


def read(commission: Commission) -> dict[Brick, Block]:
    """Read ``commission``'s map into fresh blocks, by (column, row).

    Raises:
        ValueError: if the map is too big, has a character that stands for
            nothing, or has nothing that must be broken.
    """
    if len(commission.wall) > MOST_ROWS:
        raise ValueError(f"{commission.name}: {len(commission.wall)} rows, not {MOST_ROWS}")
    blocks: dict[Brick, Block] = {}
    for row, line in enumerate(commission.wall):
        if len(line) > COLUMNS:
            raise ValueError(f"{commission.name}: row {row} is longer than {COLUMNS}")
        for column, char in enumerate(line):
            if char == EMPTY:
                continue
            kind = Kind.from_char(char)
            if kind is None:
                raise ValueError(f"{commission.name}: {char!r} stands for nothing")
            blocks[column, row] = Block(kind)
    if not any(block.kind.needed for block in blocks.values()):
        raise ValueError(f"{commission.name}: nothing to break")
    return blocks


HANDMADE = (
    Commission(
        "A farmer's sickle",  # pure ore: aim for it
        (
            "oooooooooooooo",
            "iiiiiiiiiiiiii",
            "iiiiiiiiiiiiii",
            "ii  oooooo  ii",
            "iiiiiiiiiiiiii",
        ),
    ),
    Commission(
        "A kitchen knife",  # slag in the way of the ore
        (
            "oooooooooooooo",
            "iiiiiiiiiiiiii",
            "ssiissiissiiss",
            "iiiiiiiiiiiiii",
            "iisssiiiisssii",
            "iiiiiiiiiiiiii",
        ),
    ),
    Commission(
        "A carpenter's chisel",  # carbon behind anvil stone
        (
            "  CC      CC  ",
            "##ii######ii##",
            "iiiiiooooiiiii",
            "iiiiiiiiiiiiii",
            "iissiiiiiissii",
            "iiiiiiiiiiiiii",
        ),
    ),
    Commission(
        "A guard's spear",  # cracks: leave them be
        (
            "oooooooooooooo",
            "iiiixiiiixiiii",
            "iiiiiiCCiiiiii",
            "ixiiiiiiiiiixi",
            "iiiiiiiiiiiiii",
            "iisiiiiiiiisii",
        ),
    ),
    Commission(
        "The captain's sword",  # rust: break it before it spreads
        (
            "oooCoooooCoooo",
            "iiiiiiiiiiiiii",
            "iirriiiiiirrii",
            "i##iiisxsiii##",
            "iiiiiiiiiiiiii",
            "siiiiiiiiiiiis",
        ),
    ),
)
