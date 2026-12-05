"""The games on the phone, by cabinet, with their touch controls (no Flet).

Each game's rules and drawing are the computer's (:mod:`numbergoup.games`,
:mod:`numbergoup.drawing`); a :class:`PhoneSpec` adds what's different on a
phone: how touches play it and what to tell the player. The Garden Shed,
which has no game clock, has a screen of its own (:data:`PHONE_PAGES`).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Generic, TypeVar

from numbergoup.drawing import bricks, mines, pinball, snake, store
from numbergoup.drawing.sketch import Sketch
from numbergoup.games.arcade.core import ArcadeGame, Control, Phase
from numbergoup.games.bricks import Bricks
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.mines import Level, Mines
from numbergoup.games.pinball import Pinball
from numbergoup.games.snake import Snake
from numbergoup.games.store import Store
from numbergoup.games.store_layout import TALL

G = TypeVar("G", bound=ArcadeGame)


def score_of(game: ArcadeGame) -> int:
    """Return a game's score (what the counter shows, for most games)."""
    return game.score


def not_started(game: ArcadeGame) -> bool:
    """Return whether a game waits for its first move."""
    return game.phase is Phase.READY


@dataclass(frozen=True)
class TouchButton:
    """A button under the play area that works a control: tapped, or held (``hold``)."""

    label: str
    control: Control
    hold: bool = False  # pressed while a finger is on it, let go when it lifts


@dataclass(frozen=True)
class PhoneSpec(Generic[G]):
    """One game, as the phone shows it."""

    cabinet: Cabinet
    make: Callable[[int, str], G]  # from a seed and a variant ("" if it has none)
    draw: Callable[[Sketch, G], None]
    controls: str  # how to play, such as "Swipe to steer"
    ready: str  # over the game while it waits ("": nothing)
    waiting: Callable[[G], bool] = not_started
    swipes: bool = False  # a swipe presses the arrow it points along
    taps: bool = False  # a tap is a click, in the game's units
    steers: bool = False  # a finger moving on the play area is the mouse moving (to steer by)
    halves: bool = False  # a finger on the play area's left or right half holds left or right
    buttons: tuple[TouchButton, ...] = ()  # under the play area
    flags: bool = False  # a long press is the second button, and there's a Flag mode for taps
    turns: bool = False  # drawn on its side when it's wider than tall (for the upright screen)
    variants: tuple[tuple[str, str], ...] = ()  # (key, name), such as difficulties
    counter: str = "SCORE"
    shown: Callable[[G], int] = score_of
    over_banner: bool = True
    banner_at: float | None = None


SNAKE = PhoneSpec(
    Cabinet.SNAKE,
    lambda seed, _variant: Snake(seed),
    snake.draw,
    "Swipe to steer",
    ready="Swipe to set off",
    swipes=True,
)


def make_mines(seed: int, variant: str) -> Mines:
    """Return a new Minesweeper at the difficulty ``variant``."""
    return Mines(seed, Level.from_key(variant))


MINES = PhoneSpec(
    Cabinet.MINES,
    make_mines,
    mines.draw,
    "Tap to uncover  ·  press and hold (or Flag mode) to flag  ·  tap a number to clear round it",
    ready="",
    taps=True,
    flags=True,
    turns=True,
    variants=tuple((level.key, level.label) for level in Level),
    counter="MINES LEFT",
    shown=mines.mines_left,
    over_banner=False,
)

BRICKS = PhoneSpec(
    Cabinet.BRICKS,
    lambda seed, _variant: Bricks(seed),
    bricks.draw,
    "Slide a finger anywhere to move the paddle  ·  tap to serve",
    ready="Tap to serve",
    waiting=bricks.waiting,
    taps=True,
    steers=True,
    banner_at=bricks.BANNER_AT,
)

PINBALL = PhoneSpec(
    Cabinet.PINBALL,
    lambda seed, _variant: Pinball(seed),
    pinball.draw,
    "Hold the left or right half of the table to flip  ·  hold Launch to pull the plunger,"
    " let go to launch  ·  Nudge (not too often)",
    ready="Hold Launch to pull the plunger, then let go",
    waiting=pinball.waiting,
    halves=True,
    buttons=(TouchButton("Launch", Control.ACTION, hold=True), TouchButton("Nudge", Control.UP)),
    banner_at=pinball.NOTE_Y,
)


def make_store(seed: int, variant: str) -> Store:
    """Return a new day at the shop, laid out upright (the shop has no variants)."""
    del variant
    return Store(seed, TALL)


STORE = PhoneSpec(
    Cabinet.STORE,
    make_store,
    store.draw,
    "Tap the shelf with what the customer wants to sell it  ·  Haggle asks for more (too much"
    " and they leave)  ·  Order restocks  ·  Turn away when it's gone",
    ready="Tap to open the shop",
    taps=True,
    counter="MADE",
    over_banner=False,
    banner_at=TALL.banner_at,
)

PHONE_SHELF: dict[Cabinet, PhoneSpec[Any]] = {
    Cabinet.SNAKE: SNAKE,
    Cabinet.MINES: MINES,
    Cabinet.BRICKS: BRICKS,
    Cabinet.PINBALL: PINBALL,
    Cabinet.STORE: STORE,
}
"""The games on the phone that run on the game screen (the Shed has its own)."""


PHONE_PAGES = frozenset({Cabinet.SHED})
"""The games on the phone with a screen of their own rather than a spec."""


def phone_spec_for(cabinet: Cabinet) -> PhoneSpec[Any] | None:
    """Return ``cabinet``'s phone game spec (``None``: computer only, or a screen of its own)."""
    return PHONE_SHELF.get(cabinet)


def on_phone(cabinet: Cabinet) -> bool:
    """Return whether ``cabinet``'s game can be played on the phone."""
    return cabinet in PHONE_SHELF or cabinet in PHONE_PAGES
