"""How much the app moves: the Animations setting and the motion tokens.

Motion is feedback, never the only way to learn something, and it can always be
turned down. There are three levels:

- **Full**: every animation, at its token's duration.
- **Reduced**: nothing travels, grows or bursts; colour and opacity changes and bars
  filling stay, made short.
- **Off**: nothing animates; everything shows its end state at once.

A device without a stored choice follows the system: on Windows, "Animation effects"
switched off gives Reduced. Pure data and arithmetic, so the desktop and the phone
share it.
"""

from __future__ import annotations

from enum import Enum


class Motion(str, Enum):
    """How much the app animates (the Animations setting)."""

    FULL = "full"
    REDUCED = "reduced"
    OFF = "off"

    @property
    def label(self) -> str:
        """Return the level's name as people see it."""
        return self.value.capitalize()


MOTION_SETTING = "motion"
"""The stored Animations setting: a :class:`Motion` value (stays on the device)."""

SHORT_MS = 150
"""A small change: a hover, a press, a colour or opacity change."""
MEDIUM_MS = 300
"""A change of place: a page sliding, a panel opening, a bar filling."""
LONG_MS = 500
"""A reward moment: chips rising, a level-up."""


def motion_named(value: object, default: Motion) -> Motion:
    """Return the level a stored setting names, or ``default`` for anything else."""
    try:
        return Motion(value)
    except ValueError:
        return default


def duration(ms: int, level: Motion) -> int:
    """Return how long an animation of ``ms`` runs at ``level`` (0: show its end at once)."""
    if level is Motion.OFF:
        return 0
    if level is Motion.REDUCED:
        return min(ms, SHORT_MS)
    return ms


def moves(level: Motion) -> bool:
    """Return whether things may travel, grow or burst at ``level`` (only at Full)."""
    return level is Motion.FULL
