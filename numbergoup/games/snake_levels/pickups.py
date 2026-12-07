"""What the snake can eat in the open world, and what each gives (no toolkit).

Apples, bread crusts and golden apples only add length and points. The rest
give a short effect, timed (:mod:`numbergoup.games.snake_levels.effects`), never
one for the whole run, so the level stays the only lasting strength:

* a **chilli**: bumps cost no length, and the snake's Bite is twice as hard;
* a **thimble**: the next few bites or bumps cost no length;
* **cheese**: mice and moths keep off the snake, busy with the crumbs.

Eating one again starts its time (and a thimble's blocks) afresh.
"""

from __future__ import annotations

from enum import Enum

from arcadekit.core import STEPS_A_SECOND


class Food(Enum):
    """A pickup: (map character, name, points, cells it adds, Appetite adds more, steps it lasts).

    ``steps`` is 0 for food that only feeds.
    """

    APPLE = ("a", "Apple", 1, 1, True, 0)
    CRUST = ("u", "Bread crust", 0, 1, False, 0)
    GOLDEN = ("g", "Golden apple", 5, 3, True, 0)
    CHILLI = ("p", "Chilli", 1, 0, False, STEPS_A_SECOND * 8)
    THIMBLE = ("o", "Thimble", 1, 0, False, STEPS_A_SECOND * 12)
    CHEESE = ("z", "Cheese", 1, 0, False, STEPS_A_SECOND * 10)

    def __init__(  # noqa: PLR0917 - an Enum member's value arrives as positional arguments
        self, char: str, label: str, points: int, cells: int, appetite: bool, steps: int
    ) -> None:
        """Unpack the member's value into named attributes."""
        self.char = char
        self.label = label
        self.points = points
        self.cells = cells
        self.appetite = appetite
        self.steps = steps

    @property
    def timed(self) -> bool:
        """Return whether eating it gives an effect for a while."""
        return self.steps > 0

    def growth(self, appetite: int) -> int:
        """Return the cells it adds to a snake with ``appetite`` points of Appetite."""
        return self.cells + (appetite if self.appetite else 0)

    @classmethod
    def from_char(cls, char: str) -> Food | None:
        """Return the food ``char`` stands for in a map, or ``None``."""
        return next((food for food in cls if food.char == char), None)


THIMBLE_BLOCKS = 3
"""The bites or bumps a thimble blocks before it's used up."""
CHILLI_BITE = 2
"""How many times harder the snake bites with a chilli."""
