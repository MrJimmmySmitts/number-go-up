"""The snake's stats, which come from Hearth level only (no toolkit).

Hearth level 1 gives the plain snake, which can clear every level. Each level
above it raises one stat, in turn (Bite, Hide, Reflex, Appetite, Nerve, then
Bite again), skipping a stat that is already at its most. Nothing is bought,
picked within a run or used up, so the same Hearth level always plays the same.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from arcadekit.core import STEPS_A_SECOND

ORDER = ("bite", "hide", "reflex", "appetite", "nerve")
"""The stats in the order Hearth levels raise them."""
MOST = {"bite": 3, "hide": 2, "reflex": 3, "appetite": 1, "nerve": 3}
"""How far each stat can be raised above the plain snake's."""
WINDOW = STEPS_A_SECOND * 3 // 10  # the grace window after a bump: 0.3 s
REFLEX_STEPS = STEPS_A_SECOND // 10  # each point of Reflex adds 0.1 s
NOTICE = 8  # how many cells off a chasing enemy notices the snake
NERVE_CELLS = 2  # each point of Nerve makes that 2 cells fewer


@dataclass(frozen=True)
class SnakeStats:
    """How many points the snake has in each stat, above the plain snake's (all 0)."""

    bite: int = 0
    hide: int = 0
    reflex: int = 0
    appetite: int = 0
    nerve: int = 0
    hearth: int = 1  # the Hearth level they come from

    @property
    def summary(self) -> str:
        """Return what Hearth gives the snake, in words, for showing under the board."""
        raised = [
            f"{name.capitalize()} +{getattr(self, name)}" for name in ORDER if getattr(self, name)
        ]
        if not raised:
            return f"Hearth {self.hearth}: the plain snake. Hearth tasks make it stronger"
        return f"Hearth {self.hearth}: " + " · ".join(raised)

    @property
    def damage(self) -> int:
        """Return the damage one bash does (before a thing's toughness)."""
        return 1 + self.bite

    @property
    def save_chance(self) -> float:
        """Return the chance a bump costs no length (a quarter for each point of Hide)."""
        return self.hide / 4

    @property
    def window(self) -> int:
        """Return the grace window after a bump, in steps."""
        return WINDOW + self.reflex * REFLEX_STEPS

    @property
    def growth(self) -> int:
        """Return the cells an apple adds."""
        return 1 + self.appetite

    @property
    def notice(self) -> int:
        """Return how near (in cells, across plus down) a chasing enemy must be to chase."""
        return NOTICE - self.nerve * NERVE_CELLS


def for_level(level: int) -> SnakeStats:
    """Return the stats Hearth ``level`` gives (level 1 or below: the plain snake)."""
    stats = SnakeStats()
    points = max(level - 1, 0)
    turn = 0
    while points and any(getattr(stats, name) < MOST[name] for name in ORDER):
        name = ORDER[turn % len(ORDER)]
        turn += 1
        if getattr(stats, name) < MOST[name]:
            stats = replace(stats, **{name: getattr(stats, name) + 1})
            points -= 1
    return replace(stats, hearth=max(level, 1))
