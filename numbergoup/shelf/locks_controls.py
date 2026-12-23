"""How Magical Locks is played on a device: its Controls setting (no toolkit).

Standard, as Minesweeper always was, until Hold to open is picked: the game has both
(:class:`magicallocks.controls.Controls`), and this keeps which. It stays on the device.
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from arcadeshell.spec import GameSpec
from magicallocks.embed import Controls, with_controls

from numbergoup.games.cabinets import Cabinet

CONTROLS_SETTING = "arcade.mines.controls"
"""The stored setting: a :class:`LocksControls` value (stays on the device)."""
EXPLAINED = "{open} to open a stone, {seal} to seal a trap"
"""What a choice does, for its controls to fill in."""


class LocksControls(str, Enum):
    """Which controls Magical Locks is played with."""

    STANDARD = "standard"
    HOLD = "hold"

    @property
    def label(self) -> str:
        """Return the choice's name as people see it."""
        return "Hold to open" if self is LocksControls.HOLD else "Standard"

    def used(self, *, touch: bool) -> Controls:
        """Return the game's own controls for the choice, on a touch screen or not."""
        return Controls.used(hold=self is LocksControls.HOLD, touch=touch)

    def hint(self, *, touch: bool) -> str:
        """Return what the choice does, on a touch screen or not."""
        said = self.used(touch=touch).put(EXPLAINED)
        return said[0].upper() + said[1:]


def controls_named(value: object) -> LocksControls:
    """Return the choice a stored setting names (Standard for anything else)."""
    try:
        return LocksControls(value)
    except ValueError:
        return LocksControls.STANDARD


def played_with(spec: GameSpec[Any], choice: LocksControls) -> GameSpec[Any]:
    """Return ``spec`` as ``choice`` plays it, if it's Magical Locks (any other: as it is)."""
    if spec.key != Cabinet.MINES.key:
        return spec
    return with_controls(spec, hold=choice is LocksControls.HOLD)
