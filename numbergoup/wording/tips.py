"""Tooltips' level and their flavour: shared words, no toolkit.

An element has a tooltip only where there's something useful to say: what it does
or shows, or a symbol's name. Items (a task, a stat, the coin, a quest, a savings
goal) also carry a line of flavour on their card, as an RPG item does. The Tooltips
setting picks how much shows: **Full** (with the flavour), **Useful only** (without
it) or **Off**.
"""

from __future__ import annotations

from enum import Enum


class TipLevel(str, Enum):
    """How many tooltips show (the Tooltips setting)."""

    FULL = "full"
    USEFUL = "useful"
    OFF = "off"

    @property
    def label(self) -> str:
        """Return the level's name as people see it."""
        return {"full": "Full", "useful": "Useful only", "off": "Off"}[self.value]


TIPS_SETTING = "tips"
"""The stored Tooltips setting: a :class:`TipLevel` value (stays on the device)."""

TIP_HINTS = {
    TipLevel.FULL: "Tooltips, with a line of flavour on tasks, stats, quests and other items",
    TipLevel.USEFUL: "Tooltips without the flavour",
    TipLevel.OFF: "No tooltips",
}


def tip_level_named(value: object, default: TipLevel = TipLevel.FULL) -> TipLevel:
    """Return the level a stored setting names, or ``default`` for anything else."""
    try:
        return TipLevel(value)
    except ValueError:
        return default
