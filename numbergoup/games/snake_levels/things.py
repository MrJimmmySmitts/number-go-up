"""The cast: the obstacles and enemies on a level's board (no toolkit).

Each :class:`Kind` says what a thing is: the character that stands for it in a
handmade room's map, its health (``None``: it can't be broken), whether the
snake can pass through it, whether it moves, and the points beating it is
worth. A :class:`Thing` is one of them on the board, with its health left.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

Cell = tuple[int, int]

TREASURE_TOUGHNESS = 2  # a Bite below this does nothing to a treasure crate
TREASURE_HEALTH = 3
TREASURE_POINTS = 10
NO_TOUGHNESS = 0


class Kind(Enum):
    """What a thing is: (map character, name, health, solid, moves every n steps, points).

    ``health`` is ``None`` for something that can't be broken. ``steps`` is 0 for
    an obstacle; an enemy moves one cell every ``steps`` steps.
    """

    CRATE = ("c", "Crate", 2, True, 0, 0)
    STONE = ("#", "Stone", None, True, 0, 0)
    DUST = (".", "Dust pile", 1, True, 0, 2)
    DOOR = ("D", "Locked door", None, True, 0, 0)
    CHEST = ("C", "Chest", None, True, 0, 20)
    COBWEB = ("~", "Cobweb", None, False, 0, 0)
    KEY = ("k", "Key", None, False, 0, 0)
    BUNNY = ("b", "Dust bunny", 1, True, 45, 1)
    BEETLE = ("e", "Beetle", 3, True, 30, 3)
    MOTH = ("m", "Moth", 1, True, 24, 1)
    MOUSE = ("r", "Mouse", 2, True, 36, 2)
    VACUUM = ("V", "Robot vacuum", 10, True, 42, 10)

    def __init__(  # noqa: PLR0917 - an Enum member's value arrives as positional arguments
        self, char: str, label: str, health: int | None, solid: bool, steps: int, points: int
    ) -> None:
        """Unpack the member's value into named attributes."""
        self.char = char
        self.label = label
        self.health = health
        self.solid = solid
        self.steps = steps
        self.points = points

    @property
    def locked(self) -> bool:
        """Return whether a key opens it (it can't be broken)."""
        return self is Kind.DOOR or self is Kind.CHEST

    @property
    def enemy(self) -> bool:
        """Return whether this kind moves about the board."""
        return self.steps > 0

    @classmethod
    def from_char(cls, char: str) -> Kind | None:
        """Return the kind ``char`` stands for in a map, or ``None``."""
        return next((kind for kind in cls if kind.char == char), None)


@dataclass
class Thing:
    """One obstacle or enemy on the board.

    ``toughness`` is the least Bite that harms it (0 for most things; a
    treasure crate's is higher, so it guards an optional reward). ``way`` is
    the way an enemy is going; ``rest`` counts down the steps until an enemy
    that has bitten the snake can bite again.
    """

    kind: Kind
    cell: Cell
    health: int | None = None
    toughness: int = NO_TOUGHNESS
    treasure: bool = False
    way: tuple[int, int] = (1, 0)
    rest: int = 0
    since_move: int = 0

    def __post_init__(self) -> None:
        """Start at full health, unless a health was given."""
        if self.health is None:
            self.health = self.kind.health

    @property
    def breakable(self) -> bool:
        """Return whether bashing can ever break it."""
        return self.health is not None

    @property
    def points(self) -> int:
        """Return the points beating it is worth."""
        return TREASURE_POINTS if self.treasure else self.kind.points

    def harm(self, damage: int) -> bool:
        """Take one bash of ``damage``; return whether it broke.

        A bash below its toughness does nothing; any other does at least 1.
        """
        if self.health is None or damage < self.toughness:
            return False
        self.health -= max(damage, 1)
        return self.health <= 0


def treasure_crate(cell: Cell) -> Thing:
    """Return a treasure crate at ``cell``: tough, and worth beating."""
    return Thing(Kind.CRATE, cell, TREASURE_HEALTH, toughness=TREASURE_TOUGHNESS, treasure=True)
