"""Pinball's keys and spec for the shelf (drawn by :mod:`numbergoup.drawing.pinball`)."""

from __future__ import annotations

from collections.abc import Mapping

from PySide6.QtCore import Qt

from numbergoup.drawing.pinball import NOTE_Y, draw, waiting
from numbergoup.games.arcade.core import Control
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.pinball import Pinball
from numbergoup.ui_qt.arcade.spec import GameSpec

Key = Qt.Key
KEYS: Mapping[Key, Control] = {
    Key.Key_Left: Control.LEFT,
    Key.Key_A: Control.LEFT,
    Key.Key_Z: Control.LEFT,
    Key.Key_Right: Control.RIGHT,
    Key.Key_D: Control.RIGHT,
    Key.Key_Slash: Control.RIGHT,
    Key.Key_Down: Control.ACTION,
    Key.Key_S: Control.ACTION,
    Key.Key_Return: Control.ACTION,  # once a game is over, Enter starts a new one
    Key.Key_Enter: Control.ACTION,
    Key.Key_Up: Control.UP,
    Key.Key_W: Control.UP,
}


SPEC = GameSpec(
    Cabinet.PINBALL,
    lambda seed, _variant: Pinball(seed),
    draw,
    "← and → (or Z and /) flip  ·  hold ↓ or Enter to pull the plunger, let go to launch"
    "  ·  ↑ nudges (not too often)",
    ready="Hold ↓ or Enter to pull the plunger, then let go",
    keys=KEYS,
    waiting=waiting,
    banner_at=NOTE_Y,
)
