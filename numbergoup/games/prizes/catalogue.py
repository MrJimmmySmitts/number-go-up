"""The cosmetics a box can hold, their slots and rarities, and the odds (no toolkit).

Each cosmetic dresses one **slot** of one game. Until artists draw them, each is
a placeholder: a name and a colour, which the game's drawing uses. Rarities are
the tasks' five. A box gives a rarity by :data:`ODDS` (shown to the player as
they are), then one of that rarity's cosmetics for the game. One already owned
becomes **shards** (:data:`SHARDS`), and shards buy a cosmetic of the player's
choosing (:data:`PRICES`). The numbers are a start, to tune by playing.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from enum import Enum

from numbergoup.domain.rarity import Rarity
from numbergoup.games.cabinets import Cabinet


class Slot(Enum):
    """What a cosmetic dresses: (key, name)."""

    BODY = ("body", "Body")
    HEAD = ("head", "Head")
    APPLE = ("apple", "Apple")
    BOARD = ("board", "Board")
    TRAIL = ("trail", "Trail")
    CRASH = ("crash", "Crash")

    def __init__(self, key: str, label: str) -> None:
        """Unpack the member's value into named attributes."""
        self.key = key
        self.label = label


@dataclass(frozen=True)
class Cosmetic:
    """One cosmetic: its key (unique), game, slot, name, rarity and placeholder colour."""

    key: str
    cabinet: Cabinet
    slot: Slot
    name: str
    rarity: Rarity
    colour: str


ODDS = {
    Rarity.COMMON: 60,
    Rarity.UNCOMMON: 25,
    Rarity.RARE: 10,
    Rarity.EPIC: 4,
    Rarity.LEGENDARY: 1,
}
"""The chance of each rarity from a box, out of 100."""
SHARDS = {
    Rarity.COMMON: 1,
    Rarity.UNCOMMON: 2,
    Rarity.RARE: 5,
    Rarity.EPIC: 10,
    Rarity.LEGENDARY: 25,
}
"""The shards a cosmetic already owned turns into."""
PRICES = {rarity: shards * 5 for rarity, shards in SHARDS.items()}
"""The shards a cosmetic of the player's choosing costs: five duplicates' worth."""

C, U, R, E, L = (
    Rarity.COMMON,
    Rarity.UNCOMMON,
    Rarity.RARE,
    Rarity.EPIC,
    Rarity.LEGENDARY,
)
_SNAKE = (
    (Slot.BODY, "moss", "Moss", C, "#5b8c3a"),
    (Slot.BODY, "sand", "Sand", C, "#c9a66b"),
    (Slot.BODY, "rust", "Rust", U, "#b5562d"),
    (Slot.BODY, "ocean", "Ocean", R, "#1f7a99"),
    (Slot.BODY, "ember", "Ember", E, "#e0592a"),
    (Slot.BODY, "gold", "Gold", L, "#d4a017"),
    (Slot.HEAD, "pebble", "Pebble", C, "#6b6f76"),
    (Slot.HEAD, "acorn", "Acorn", U, "#8a5a2b"),
    (Slot.HEAD, "crown", "Crown", E, "#e6b800"),
    (Slot.APPLE, "pear", "Pear", C, "#b5c934"),
    (Slot.APPLE, "plum", "Plum", U, "#7d3c98"),
    (Slot.APPLE, "starfruit", "Starfruit", R, "#f4c430"),
    (Slot.APPLE, "golden-apple", "Golden apple", L, "#ffd700"),
    (Slot.BOARD, "linen", "Linen", C, "#efe6d2"),
    (Slot.BOARD, "slate", "Slate", U, "#4a5560"),
    (Slot.BOARD, "meadow", "Meadow", R, "#cfe8b8"),
    (Slot.TRAIL, "dust", "Dust", C, "#a89f91"),
    (Slot.TRAIL, "sparks", "Sparks", R, "#ff8c00"),
    (Slot.TRAIL, "starlight", "Starlight", E, "#b0c4ff"),
    (Slot.CRASH, "thud", "Thud", C, "#8b0000"),
    (Slot.CRASH, "splat", "Splat", U, "#c71585"),
    (Slot.CRASH, "fireworks", "Fireworks", L, "#ff4500"),
)
CATALOGUE = tuple(
    Cosmetic(f"snake.{key}", Cabinet.SNAKE, slot, name, rarity, colour)
    for slot, key, name, rarity, colour in _SNAKE
)
"""Every cosmetic, by game (only Snake's so far)."""
BY_KEY = {cosmetic.key: cosmetic for cosmetic in CATALOGUE}


def of(cabinet: Cabinet) -> tuple[Cosmetic, ...]:
    """Return ``cabinet``'s cosmetics."""
    return tuple(cosmetic for cosmetic in CATALOGUE if cosmetic.cabinet is cabinet)


def has_prizes(cabinet: Cabinet) -> bool:
    """Return whether ``cabinet`` has cosmetics to win."""
    return bool(of(cabinet))


def pick(cabinet: Cabinet, rng: random.Random) -> Cosmetic:
    """Return the cosmetic a box of ``cabinet``'s holds: a rarity by :data:`ODDS`, then one.

    A rarity the game has nothing of gives the nearest rarer one it has (or, failing
    that, commoner).

    Raises:
        ValueError: if ``cabinet`` has no cosmetics.
    """
    choices = of(cabinet)
    if not choices:
        raise ValueError(f"{cabinet.label} has no cosmetics")
    rarity = rng.choices(list(ODDS), weights=list(ODDS.values()))[0]
    held = sorted({c.rarity for c in choices}, key=lambda r: (r.rank < rarity.rank, r.rank))
    rarity = rarity if rarity in held else held[0]
    return rng.choice([c for c in choices if c.rarity is rarity])
