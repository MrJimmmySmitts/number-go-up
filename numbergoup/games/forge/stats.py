"""The smith's stats, which come from the character's level only (no toolkit).

Level 1 gives the plain smith, who can clear every wall. Each level above
it raises one stat in turn (Arm, Grip, Temper, Eye, Stamina, then Arm again),
up to each one's most (:func:`~numbergoup.games.arcade.growth.raise_in_turn`).
"""

from __future__ import annotations

from dataclasses import dataclass

from arcadekit.core import STEPS_A_SECOND

from numbergoup.games.arcade.growth import raise_in_turn
from numbergoup.games.brick_court import BALLS, PADDLE_WIDTH

ORDER = ("arm", "grip", "temper", "eye", "stamina")
"""The stats in the order character levels raise them."""
MOST = {"arm": 2, "grip": 2, "temper": 2, "eye": 2, "stamina": 2}
"""How far each stat can be raised above the plain smith's."""
GRIP_WIDTH = 0.8  # each point of Grip widens the paddle this much, in units
HEAT_STEPS = STEPS_A_SECOND * 2  # the ball warms a level every 2 s off the paddle
TEMPER_STEPS = STEPS_A_SECOND // 2  # each point of Temper makes that 0.5 s longer


@dataclass(frozen=True)
class SmithStats:
    """How many points the smith has in each stat, above the plain smith's (all 0)."""

    arm: int = 0
    grip: int = 0
    temper: int = 0
    eye: int = 0
    stamina: int = 0
    level: int = 1  # the character level they come from

    @property
    def summary(self) -> str:
        """Return what the level gives the smith, in words, for showing under the field."""
        raised = [
            f"{name.capitalize()} +{getattr(self, name)}" for name in ORDER if getattr(self, name)
        ]
        if not raised:
            return f"Level {self.level}: the plain smith. Tasks make you stronger"
        return f"Level {self.level}: " + " · ".join(raised)

    @property
    def damage(self) -> int:
        """Return the damage one hit does."""
        return 1 + self.arm

    @property
    def paddle_width(self) -> float:
        """Return the paddle's width, in units."""
        return PADDLE_WIDTH + self.grip * GRIP_WIDTH

    @property
    def heat_steps(self) -> int:
        """Return the steps off the paddle the ball takes to warm one level."""
        return HEAT_STEPS + self.temper * TEMPER_STEPS

    @property
    def balls(self) -> int:
        """Return the balls a run starts with."""
        return BALLS + self.stamina

    @property
    def sees_rust(self) -> bool:
        """Return whether rust shows where it will spread next (Eye 1)."""
        return self.eye >= 1

    @property
    def sees_cracks(self) -> bool:
        """Return whether cracks show where they would run (Eye 2)."""
        return self.eye >= 2


def for_level(level: int) -> SmithStats:
    """Return the stats character ``level`` gives (level 1 or below: the plain smith)."""
    return SmithStats(**raise_in_turn(level, ORDER, MOST), level=max(level, 1))
