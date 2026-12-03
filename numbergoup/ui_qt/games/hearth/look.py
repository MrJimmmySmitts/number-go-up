"""How the hearth fire looks and reads: its icons and the words for the fire."""

from __future__ import annotations

from numbergoup.service.hearth import HearthState
from numbergoup.ui_qt.games.taproom.look import duration_text

HEARTH_ICON = "\N{FIRE}"
OUT_ICON = "\N{WOOD}"


def fire_text(state: HearthState) -> str:
    """Return how the fire is, such as ``Burning: 3h 20m left``."""
    if state.burning:
        return f"Burning: {duration_text(state.left)} left"
    return "The fire is out: stoke it to make warmth again."


def level_text(state: HearthState) -> str:
    """Return what Hearth level does for the fire now."""
    return (
        f"Hearth level {state.hearth_level}  ·  a stoke burns {state.burn_hours}h"
        f"  ·  {state.rate:g} warmth an hour while it's lit"
    )
