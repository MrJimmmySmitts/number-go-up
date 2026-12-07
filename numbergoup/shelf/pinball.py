"""Pinball's keys and spec (rules and drawing from the app's own)."""

from __future__ import annotations

from collections.abc import Mapping

from arcadekit.core import Control
from arcadeshell.spec import GameSpec, TouchButton

from numbergoup.drawing.pinball import NOTE_Y, draw, waiting
from numbergoup.games.arcade.player import Player
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.pinball import Pinball
from numbergoup.shelf.named import named

KEYS: Mapping[str, Control] = {
    "Left": Control.LEFT,
    "A": Control.LEFT,
    "Z": Control.LEFT,
    "Right": Control.RIGHT,
    "D": Control.RIGHT,
    "Slash": Control.RIGHT,
    "Down": Control.ACTION,
    "S": Control.ACTION,
    "Return": Control.ACTION,  # once a game is over, Enter starts a new one
    "Enter": Control.ACTION,
    "Up": Control.UP,
    "W": Control.UP,
}
"""The flippers on either side of the keyboard, the plunger below, a nudge above."""


def make(seed: int, variant: str, player: Player) -> Pinball:
    """Return a new table (it has no variants; ``player`` isn't used yet)."""
    del variant, player
    return Pinball(seed)


SPEC = GameSpec(
    **named(Cabinet.PINBALL),
    make=make,
    draw=draw,
    ready="Hold ↓ or Enter to pull the plunger, then let go",
    waiting=waiting,
    banner_at=NOTE_Y,
    controls="← and → (or Z and /) flip  ·  hold ↓ or Enter to pull the plunger, let go to"
    " launch  ·  ↑ nudges (not too often)",
    keys=KEYS,
    touch_help=(
        "Hold the left or right half of the table to flip that flipper; two fingers hold both.",
        "Hold Launch to pull the plunger back, and let go to launch.",
        "Tap Nudge to nudge the table, but not too often or it tilts.",
    ),
    touch_ready="Hold Launch to pull the plunger, then let go",
    halves=True,
    buttons=(TouchButton("Launch", Control.ACTION, hold=True), TouchButton("Nudge", Control.UP)),
)
