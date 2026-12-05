"""Generated commissions, for after the handmade ones (no toolkit).

A wall is built from the cast with the game's seeded randomness, deeper and
with more bad blocks as the run goes on. Kinds come in as the handmade walls
brought them: carbon first, then cracks, then rust. Anvil stone comes in short
runs, at most one a row, so it can never shut a block in (a block is reached
from below, or from the gap above the wall).
"""

from __future__ import annotations

import random

from numbergoup.games.brick_court import COLUMNS
from numbergoup.games.forge.blocks import Kind
from numbergoup.games.forge.commissions import EMPTY, MOST_ROWS, Commission

ITEMS = (
    "horseshoe",
    "hinge",
    "hatchet",
    "trowel",
    "dagger",
    "cleaver",
    "lantern hook",
    "ploughshare",
    "halberd",
    "longsword",
)
LONGEST_ANVIL = 4


def generate(depth: int, rng: random.Random) -> Commission:
    """Return a wall for the ``depth``-th commission after the handmade ones (0 first)."""
    rows = min(6 + depth // 2, MOST_ROWS)
    chances = {
        Kind.ORE: 0.15,
        Kind.CARBON: 0.04 + 0.01 * min(depth, 4),
        Kind.SLAG: 0.08 + 0.01 * min(depth, 8),
        Kind.CRACK: 0.03 if depth >= 1 else 0.0,
        Kind.RUST: 0.03 if depth >= 2 else 0.0,
    }
    wall = []
    for row in range(rows):
        line = [_pick(rng, chances) for _ in range(COLUMNS)]
        if row and rng.random() < min(0.15 + 0.05 * depth, 0.5):
            length = rng.randint(2, LONGEST_ANVIL)
            start = rng.randrange(COLUMNS - length + 1)
            line[start : start + length] = [Kind.ANVIL.char] * length
        if rng.random() < 0.1:
            gap = rng.randrange(COLUMNS - 1)
            line[gap : gap + 2] = [EMPTY, EMPTY]
        wall.append("".join(line))
    item = ITEMS[rng.randrange(len(ITEMS))]
    return Commission(f"A {item}", tuple(wall))


def _pick(rng: random.Random, chances: dict[Kind, float]) -> str:
    roll = rng.random()
    for kind, chance in chances.items():
        if roll < chance:
            return kind.char
        roll -= chance
    return Kind.IRON.char
