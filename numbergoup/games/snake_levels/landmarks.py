"""The open world's landmarks: handmade chunks with a chest, found further out (no toolkit).

A landmark takes the place of a made chunk now and then
(:func:`~numbergoup.games.snake_levels.chunks.make_chunk`): about one chunk in
:data:`CHANCE` from the ring it first comes in. Each holds a chest behind locked
doors, crates or enemies, and the keys to reach it, so a landmark never needs a
key from anywhere else. Like every chunk, its edge is open and no stone cuts a
cell off (a door is a way through, for a snake with a key).
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from numbergoup.games.snake_levels.maps import SIZE

CHANCE = 0.12
"""The chance a chunk far enough out is a landmark."""
CHUNK = tuple[str, ...]


@dataclass(frozen=True)
class Landmark:
    """A handmade chunk: its name, the first ring it's found in, and its map."""

    name: str
    first: int
    rows: CHUNK


def _padded(*rows: str) -> CHUNK:
    """Return ``rows`` with empty rows after them, to a chunk's height."""
    return rows + ("",) * (SIZE - len(rows))


LANDMARKS = (
    Landmark(
        "The stone garden",
        2,
        _padded(
            "",
            "",
            "   k",
            "",
            "     ######",
            "     #k   #",
            "     # C  #",
            "     #    D",
            "     #    #",
            "     ######",
            "",
            "  a        a",
        ),
    ),
    Landmark(
        "The pantry",
        3,
        _padded(
            "",
            "",
            "  m      ccc",
            "         cCc",
            "         ccc",
            "",
            "   z",
            "",
            "       ~~~",
            "       ~k~",
            "       ~~~",
            "",
            "  m         a",
        ),
    ),
    Landmark(
        "The mouse hole",
        4,
        _padded(
            "",
            "  k",
            "",
            "    ########",
            "    #  r   #",
            "    # #### #",
            "    # #C # #",
            "    # #  D #",
            "    # #### #",
            "    #k     D",
            "    ########",
            "",
            "            r",
            "  o        k",
        ),
    ),
    Landmark(
        "The vacuum's lair",
        5,
        _padded(
            "",
            "",
            "  ############",
            "  #V         #",
            "  #          #",
            "  #   C  k   #",
            "  #          #",
            "  #          #",
            "  #   ~  ~   D",
            "  #          #",
            "  ######D#####",
            "",
            "     p",
            "            u",
            "  k",
        ),
    ),
)
"""Every landmark, by the first ring it's found in."""


def landmark_for(seed: int, ring: int, place: str) -> Landmark | None:
    """Return the landmark the chunk at ``place`` in ``ring`` is, for a run with ``seed``.

    ``None`` for most chunks. It has its own randomness, so whether a chunk is a
    landmark leaves how every other chunk is made alone.
    """
    found = [landmark for landmark in LANDMARKS if ring >= landmark.first]
    if not found:
        return None
    rng = random.Random(f"{seed}:{place}:landmark")  # noqa: S311 - a game, seeded to repeat
    if rng.random() >= CHANCE:
        return None
    return rng.choice(found)
