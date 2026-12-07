"""The timed effects pickups give the snake, and how long each has left (no toolkit).

Each effect counts down one step at a time while the game plays; a thimble's
also ends once its blocks are used up. What each does is the crawler's
(:mod:`numbergoup.games.snake_levels.crawl`) and the enemies' to read.
"""

from __future__ import annotations

from arcadekit.core import STEPS_A_SECOND

from numbergoup.games.snake_levels.pickups import THIMBLE_BLOCKS, Food


class Effects:
    """The effects on the snake now, with the steps each has left."""

    def __init__(self) -> None:
        """Start with none."""
        self.left: dict[Food, int] = {}
        self.blocks = 0  # a thimble's bites or bumps still to block

    def start(self, food: Food) -> None:
        """Start ``food``'s effect afresh (nothing, for food that only feeds)."""
        if not food.timed:
            return
        self.left[food] = food.steps
        if food is Food.THIMBLE:
            self.blocks = THIMBLE_BLOCKS

    def tick(self) -> None:
        """Count every effect down a step, ending those that run out."""
        for food in list(self.left):
            self.left[food] -= 1
            if self.left[food] <= 0:
                self._end(food)

    def on(self, food: Food) -> bool:
        """Return whether ``food``'s effect is on now."""
        return food in self.left

    def block(self) -> bool:
        """Use a thimble's block, if one is on; return whether one was."""
        if not self.on(Food.THIMBLE):
            return False
        self.blocks -= 1
        if self.blocks <= 0:
            self._end(Food.THIMBLE)
        return True

    def shown(self) -> list[tuple[Food, int]]:
        """Return each effect on and the whole seconds it has left (rounded up), in order."""
        return [
            (food, -(-self.left[food] // STEPS_A_SECOND)) for food in Food if food in self.left
        ]

    def _end(self, food: Food) -> None:
        del self.left[food]
        if food is Food.THIMBLE:
            self.blocks = 0
