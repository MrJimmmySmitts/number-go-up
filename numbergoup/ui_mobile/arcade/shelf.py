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

from arcadekit.core import ArcadeGame, Control, Phase
from sketchkit.sketch import Sketch

from numbergoup.drawing import bricks, mines, pinball, store
from numbergoup.drawing.forge import draw_bricks, waiting
from numbergoup.drawing.snake_levels import draw_snake
from numbergoup.games.arcade.player import Player
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.forge.modes import MODES as BRICK_MODES
from numbergoup.games.forge.modes import boxes_earned as bricks_boxes
from numbergoup.games.forge.modes import make as make_bricks
from numbergoup.games.mines import Level, Mines
from numbergoup.games.pinball import Pinball
from numbergoup.games.snake_levels.modes import MODES, boxes_earned, make
from numbergoup.games.store import Store
from numbergoup.games.store_layout import TALL

G = TypeVar("G", bound=ArcadeGame)


def score_of(game: ArcadeGame) -> int:
    """Return a game's score (what the counter shows, for most games)."""
    return game.score


def no_prizes(game: ArcadeGame) -> int:
    """Return the prize boxes a game has earned: none, for a game without prizes."""
    del game
    return 0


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
    make: Callable[[int, str, Player], G]  # from a seed, a variant ("" if none), the player
    draw: Callable[[Sketch, G], None]
    controls: tuple[str, ...]  # how to play, a line each (shown by the help button)
    ready: str  # over the game while it waits ("": nothing)
    waiting: Callable[[G], bool] = not_started
    taps: bool = False  # a tap is a click, in the game's units
    slides: bool = False  # a strip under the play area: a finger along it steers (the paddle)
    pad: bool = False  # four arrow buttons under the play area, pressed while touched
    restarts: bool = False  # a tap on the play area once it's over starts a new game
    new_label: str = "New game"  # the button that starts again
    halves: bool = False  # a finger on the play area's left or right half holds left or right
    buttons: tuple[TouchButton, ...] = ()  # under the play area
    tap_flags: bool = False  # a tap is the second button (a flag); a press and hold, the first
    zooms: bool = False  # drag to move round it, pinch to zoom; a map shows the whole
    overview: Callable[[Sketch, G, tuple[float, float, float, float]], None] | None = None
    variants: tuple[tuple[str, str], ...] = ()  # (key, name), such as difficulties
    counter: str = "SCORE"
    shown: Callable[[G], int] = score_of
    over_banner: bool = True
    banner_at: float | None = None
    prizes: Callable[[G], int] = no_prizes  # the prize boxes the game has earned so far


SNAKE = PhoneSpec(
    Cabinet.SNAKE,
    make,
    draw_snake,
    (
        "Tap the arrows under the board to steer.",
        "Tap the board, or an arrow, to set off.",
        "Explore: the world has no edge, and gets harder each ring further out. Your length"
        " is your health: running into something costs a cell; turn away, or keep going to"
        " bash it. Apples don't grow back, so keep moving.",
        "Pickups last a few seconds: a chilli makes bumps free and your bite hotter, a"
        " thimble blocks the next bites, and cheese keeps mice and moths away.",
        "Landmarks further out hide a chest: find the keys to open their doors and the"
        " chest, for a prize box.",
        "Classic: eat apples to grow, and don't hit the walls or yourself. It speeds up as it"
        " grows.",
        "Once it's over, tap the board to play again.",
    ),
    ready="Tap, or an arrow, to set off",
    taps=True,
    pad=True,
    restarts=True,
    new_label="Reset",
    variants=MODES,
    prizes=boxes_earned,
)


def make_mines(seed: int, variant: str, player: Player) -> Mines:
    """Return a new Minesweeper at the difficulty ``variant`` (``player`` isn't used yet)."""
    del player
    return Mines(seed, Level.from_key(variant))


MINES = PhoneSpec(
    Cabinet.MINES,
    make_mines,
    mines.draw,
    (
        "Tap a covered square to flag it; tap it again to take the flag off.",
        "Press and hold a covered square to uncover it.",
        "Tap a number to uncover the squares round it, once at least that many are flagged.",
        "Drag to move round the board, and pinch to zoom; the map shows where you are.",
        "Squares can be tapped once they're big enough: zoom in if it says so.",
    ),
    ready="",
    taps=True,
    tap_flags=True,
    zooms=True,
    overview=mines.overview,
    variants=tuple((level.key, level.label) for level in Level),
    counter="MINES LEFT",
    shown=mines.mines_left,
    over_banner=False,
)

BRICKS = PhoneSpec(
    Cabinet.BRICKS,
    make_bricks,
    draw_bricks,
    (
        "Slide a finger along the strip under the play area to move the paddle.",
        "Tap the play area, or the strip, to serve.",
        "Classic: clear both walls of bricks with three balls.",
        "Forge: each wall is a blade. Break ore and carbon to raise its quality; slag, cracks"
        " and rust lower it, and can be left standing. The ball heats up away from the"
        " paddle, which makes every block count more: tap Quench to cool it.",
        "Once it's over, tap the play area to play again.",
    ),
    ready="Tap to serve",
    waiting=waiting,
    taps=True,
    slides=True,
    restarts=True,
    new_label="Reset",
    buttons=(TouchButton("Quench", Control.DOWN),),
    banner_at=bricks.BANNER_AT,
    variants=BRICK_MODES,
    prizes=bricks_boxes,
)

PINBALL = PhoneSpec(
    Cabinet.PINBALL,
    lambda seed, _variant, _player: Pinball(seed),
    pinball.draw,
    (
        "Hold the left or right half of the table to flip that flipper; two fingers hold both.",
        "Hold Launch to pull the plunger back, and let go to launch.",
        "Tap Nudge to nudge the table, but not too often or it tilts.",
    ),
    ready="Hold Launch to pull the plunger, then let go",
    waiting=pinball.waiting,
    halves=True,
    buttons=(TouchButton("Launch", Control.ACTION, hold=True), TouchButton("Nudge", Control.UP)),
    banner_at=pinball.NOTE_Y,
)


def make_store(seed: int, variant: str, player: Player) -> Store:
    """Return a new day at the shop, laid out upright (no variants; ``player`` isn't used yet)."""
    del variant, player
    return Store(seed, TALL)


STORE = PhoneSpec(
    Cabinet.STORE,
    make_store,
    store.draw,
    (
        "Tap the shelf with what the customer at the front wants, to sell it at their offer.",
        "Haggle asks for more; push past their limit and they leave without buying.",
        "Order restocks a shelf: the crate is paid for now and arrives a few seconds later.",
        "Turn away a customer whose good has run out. Anyone kept waiting too long walks out,"
        " costing a star.",
    ),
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
