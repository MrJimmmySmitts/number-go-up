"""What the UI needs to know to put a game on screen: a :class:`GameSpec`.

Each game's spec says how to make a game from a seed, a variant (such as a
difficulty) and the player (:class:`~numbergoup.games.arcade.player.Player`),
how to draw it with a :class:`~sketchkit.qt.sketch.QtSketch`, which keys do
what, what to tell the player, and what the score bar's counter shows. The shelf
(:mod:`numbergoup.ui_qt.arcade.shelf`) holds the spec of every built game.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Generic, TypeVar

from arcadekit.core import ArcadeGame, Control, Phase
from PySide6.QtCore import Qt
from sketchkit.sketch import Sketch

from numbergoup.games.arcade.player import Player
from numbergoup.games.cabinets import Cabinet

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


def score_of(game: ArcadeGame) -> int:
    """Return a game's score (what the counter shows, for most games)."""
    return game.score


def no_prizes(game: ArcadeGame) -> int:
    """Return the prize boxes a game has earned: none, for a game without prizes."""
    del game
    return 0


def not_started(game: ArcadeGame) -> bool:
    """Return whether a game waits for its first move (when most games say how to start)."""
    return game.phase is Phase.READY


@dataclass(frozen=True)
class GameSpec(Generic[G]):
    """One game, as the UI shows it."""

    cabinet: Cabinet
    make: Callable[[int, str, Player], G]  # from a seed, a variant ("" if none), the player
    draw: Callable[[Sketch, G], None]
    controls: str  # how to play, such as "Arrow keys steer"
    ready: str = "Press an arrow key to start"  # over the game while it waits ("": nothing)
    waiting: Callable[[G], bool] = not_started  # when it shows
    keys: Mapping[Key, Control] = field(default_factory=lambda: DEFAULT_KEYS)
    variants: tuple[tuple[str, str], ...] = ()  # (key, name), such as difficulties
    counter: str = "SCORE"  # the score bar's first figure
    shown: Callable[[G], int] = score_of  # what it shows
    over_banner: bool = True  # say "Game over" over the play (False: leave the field in sight)
    follows_mouse: bool = False  # pass the mouse's moves to the game (to steer by)
    banner_at: float | None = None  # how far down the play its notes sit (None: near the top)
    prizes: Callable[[G], int] = no_prizes  # the prize boxes the game has earned so far
