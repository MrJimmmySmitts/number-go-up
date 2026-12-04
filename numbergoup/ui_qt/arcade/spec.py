"""What the UI needs to know to put a game on screen: a :class:`GameSpec`.

Each game's spec says how to make a game from a seed, how to draw it with a
:class:`~numbergoup.ui_qt.arcade.sketch.Sketch`, which keys do what and what
to tell the player. The shelf (:mod:`numbergoup.ui_qt.arcade.shelf`) holds
the spec of every game that's been built.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Generic, TypeVar

from PySide6.QtCore import Qt

from numbergoup.games.arcade.core import ArcadeGame, Control
from numbergoup.games.cabinets import Cabinet
from numbergoup.ui_qt.arcade.sketch import Sketch

Key = Qt.Key
DEFAULT_KEYS: Mapping[Key, Control] = {
    Key.Key_Left: Control.LEFT,
    Key.Key_A: Control.LEFT,
    Key.Key_Right: Control.RIGHT,
    Key.Key_D: Control.RIGHT,
    Key.Key_Up: Control.UP,
    Key.Key_W: Control.UP,
    Key.Key_Down: Control.DOWN,
    Key.Key_S: Control.DOWN,
    Key.Key_Return: Control.ACTION,  # once a game is over, Enter starts a new one
    Key.Key_Enter: Control.ACTION,
    Key.Key_X: Control.ALT,
}
G = TypeVar("G", bound=ArcadeGame)
PAUSE_KEY = Key.Key_Space
AGAIN_KEYS = (Key.Key_Return, Key.Key_Enter)


def no_variant(_game: ArcadeGame) -> str:
    """Return the variant of a game that has none."""
    return ""


@dataclass(frozen=True)
class GameSpec(Generic[G]):
    """One game, as the UI shows it."""

    cabinet: Cabinet
    make: Callable[[int], G]
    draw: Callable[[Sketch, G], None]
    controls: str  # how to play, such as "Arrow keys steer"
    ready: str = "Press an arrow key to start"
    keys: Mapping[Key, Control] = field(default_factory=lambda: DEFAULT_KEYS)
    variant: Callable[[G], str] = no_variant  # such as a difficulty
