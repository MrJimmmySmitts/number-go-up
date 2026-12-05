"""How a game's stats grow with the level of its stat (no toolkit).

Level 1 gives the plain stats (all 0), which can play every level. Each level
above it raises one stat, in turn, skipping a stat already at its most. Nothing
is bought, picked within a run or used up, so the same level always plays the
same. Snake's levels and the forge share this.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence


def raise_in_turn(level: int, order: Sequence[str], most: Mapping[str, int]) -> dict[str, int]:
    """Return each stat's points at ``level``, raised in ``order``, up to ``most``."""
    points = dict.fromkeys(order, 0)
    left = max(level - 1, 0)
    turn = 0
    while left and any(points[name] < most[name] for name in order):
        name = order[turn % len(order)]
        turn += 1
        if points[name] < most[name]:
            points[name] += 1
            left -= 1
    return points
