"""The Town Square's eight games, its Side Quests (no toolkit).

They were built one at a time, simplest first: Snake (now Expeditions),
Minesweeper (now Magical Locks), Brick Breaker (now The Forge), Pinball (now
Dungeon Delve), the Greenhouse, the Storefront (now Arcane Supplies), The Princess'
Tower, then The Fortune Teller.
Each game's rules live in its own module of :mod:`numbergoup.games`, most built
on the shared arcade core (:mod:`numbergoup.games.arcade`), or in a game of its
own that the app imports (The Forge, the Greenhouse, Magical Locks, Expeditions,
Dungeon Delve, Arcane Supplies, The Princess' Tower, The Fortune Teller). See
``docs/tavern-games.md``.
"""

from __future__ import annotations

from enum import Enum


class Cabinet(Enum):
    """One game: (key, name, what it's about, whether it's against the clock).

    A game played against the clock (``timed``) is won or lost, and its record is
    its fastest win; any other game's record is its highest score.
    """

    SNAKE = (
        "snake",
        "Expeditions",
        "Lead a party of adventurers out into the wilderness, as far as you can.",
    )
    MINES = (
        "mines",
        "Magical Locks",
        "Dissipate a lock's arcane energies without setting off a trap.",
        True,
    )
    BRICKS = (
        "bricks",
        "The Forge",
        "Work the ball like a hammer: forge blades from hot metal before it cools.",
    )
    PINBALL = (
        "pinball",
        "Dungeon Delve",
        "Take a party down a dungeon, floor by floor, on the pinball table.",
    )
    SHED = (
        "shed",
        "Greenhouse",
        "Pot, water and feed your plants; keep the weeds and bugs down.",
    )
    STORE = (
        "store",
        "Arcane Supplies",
        "Keep a magic shop for a week, between the guild, the townsfolk and the guard.",
    )
    TOWER = (
        "tower",
        "The Princess' Tower",
        "Hold the tower against the knights come to rescue a princess who'd rather they didn't.",
    )
    FORTUNE = (
        "fortune",
        "The Fortune Teller",
        "Play solitaire at a fortune teller's table, where every deal can be won.",
        True,
    )

    def __init__(self, key: str, label: str, blurb: str, timed: bool = False) -> None:
        """Unpack the member's value into named attributes."""
        self.timed = timed
        self.key = key
        self.label = label
        self.blurb = blurb

    @classmethod
    def from_key(cls, key: object) -> Cabinet | None:
        """Return the cabinet stored as ``key``, or ``None``."""
        return next((cabinet for cabinet in cls if cabinet.key == key), None)
