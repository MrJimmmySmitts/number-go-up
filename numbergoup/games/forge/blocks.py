"""The forge's cast: the blocks a blade is made of (no toolkit).

Good blocks raise the blade's quality when broken, bad ones lower it, plain
iron leaves it alone, and anvil stone never breaks. A wall is cleared when
every breakable block that isn't bad is gone, so bad blocks may be left
standing: going round them is a real choice.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Kind(Enum):
    """A kind of block: (map character, name, health, quality, points, bad).

    ``health`` ``None`` never breaks; ``quality`` is what breaking one does to the
    blade (before heat).
    """

    IRON = ("i", "Plain iron", 1, 0, 1, False)
    ORE = ("o", "Pure ore", 1, 3, 2, False)
    CARBON = ("C", "Carbon", 3, 8, 5, False)
    SLAG = ("s", "Slag", 1, -5, 1, True)
    CRACK = ("x", "Crack", 1, -3, 1, True)
    RUST = ("r", "Rust", 1, -4, 1, True)
    ANVIL = ("#", "Anvil stone", None, 0, 0, False)

    def __init__(  # noqa: PLR0917 - an Enum member's value arrives as positional arguments
        self, char: str, label: str, health: int | None, quality: int, points: int, bad: bool
    ) -> None:
        """Unpack the member's value into named attributes."""
        self.char = char
        self.label = label
        self.health = health
        self.quality = quality
        self.points = points
        self.bad = bad

    @property
    def breakable(self) -> bool:
        """Return whether it can be broken."""
        return self.health is not None

    @property
    def needed(self) -> bool:
        """Return whether the wall isn't cleared while one stands (breakable, not bad).

        These are also what a crack or rust spreads into.
        """
        return self.breakable and not self.bad

    @classmethod
    def from_char(cls, char: str) -> Kind | None:
        """Return the kind a map character stands for (``None``: none)."""
        return next((kind for kind in cls if kind.char == char), None)


@dataclass
class Block:
    """A block in the wall: its kind and the health it has left."""

    kind: Kind
    health: int = 0  # (0 for anvil stone, which never breaks)

    def __post_init__(self) -> None:
        """Start at the kind's health, unless given."""
        if not self.health:
            self.health = self.kind.health or 0

    def harm(self, damage: int) -> bool:
        """Take ``damage`` (at least 1); return whether it broke."""
        if not self.kind.breakable:
            return False
        self.health -= max(damage, 1)
        return self.health <= 0
