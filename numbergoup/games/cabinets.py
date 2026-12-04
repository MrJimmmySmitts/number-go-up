"""The Tavern's six games, one per stat (no toolkit).

They're built one at a time, simplest first: Snake, Minesweeper, Brick
Breaker, Pinball, the Garden Shed, then the Storefront. Each game's rules live
in its own module of :mod:`numbergoup.games`, built on the shared arcade core
(:mod:`numbergoup.games.arcade`). Until a game is built, its cabinet says it's
coming. See ``docs/tavern-games.md``.
"""

from __future__ import annotations

from enum import Enum

from numbergoup.domain.skills import Skill


class Cabinet(Enum):
    """One stat's game: (key, name, stat, what it's about, whether it's against the clock).

    A game played against the clock (``timed``) is won or lost, and its record is
    its fastest win; any other game's record is its highest score.
    """

    SNAKE = ("snake", "Snake", Skill.HEARTH, "Eat, grow longer, and don't run into yourself.")
    MINES = (
        "mines",
        "Minesweeper",
        Skill.WITS,
        "Clear the field without setting off a mine.",
        True,
    )
    BRICKS = ("bricks", "Brick Breaker", Skill.MIGHT, "Bounce the ball to break every brick.")
    PINBALL = ("pinball", "Pinball", Skill.SPIRIT, "Keep the ball in play with the flippers.")
    SHED = (
        "shed",
        "Garden Shed",
        Skill.VIGOUR,
        "Pot, water and feed your plants; keep the weeds and bugs down.",
    )
    STORE = ("store", "Storefront", Skill.KINSHIP, "Serve the customers who visit your shop.")

    def __init__(self, key: str, label: str, stat: Skill, blurb: str, timed: bool = False) -> None:
        """Unpack the member's value into named attributes."""
        self.timed = timed
        self.key = key
        self.label = label
        self.stat = stat
        self.blurb = blurb

    @classmethod
    def from_key(cls, key: object) -> Cabinet | None:
        """Return the cabinet stored as ``key``, or ``None``."""
        return next((cabinet for cabinet in cls if cabinet.key == key), None)
