"""Brick Breaker's spec: the classic and the forge (rules and drawing from the app's own)."""

from __future__ import annotations

from arcadekit.core import Control
from arcadeshell.spec import GameSpec, TouchButton

from numbergoup.drawing.bricks import BANNER_AT
from numbergoup.drawing.forge import draw_bricks, waiting
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.forge.modes import MODES, boxes_earned, make
from numbergoup.shelf.named import named

SPEC = GameSpec(
    **named(Cabinet.BRICKS),
    make=make,
    draw=draw_bricks,
    ready="Press Enter or ↑, or click, to serve",
    waiting=waiting,
    banner_at=BANNER_AT,
    variants=MODES,
    prizes=boxes_earned,
    controls="Arrow keys, A and D, or the mouse move the paddle  ·  Enter, ↑ or a click serves"
    "  ·  At the forge, ↓ or S quenches a hot ball",
    follows_mouse=True,
    touch_help=(
        "Slide a finger along the strip under the play area to move the paddle.",
        "Tap the play area, or the strip, to serve.",
        "Classic: clear both walls of bricks with three balls.",
        "Forge: each wall is a blade. Break ore and carbon to raise its quality; slag, cracks"
        " and rust lower it, and can be left standing. The ball heats up away from the"
        " paddle, which makes every block count more: tap Quench to cool it.",
        "Once it's over, tap the play area to play again.",
    ),
    touch_ready="Tap to serve",
    taps=True,
    slides=True,
    restarts=True,
    new_label="Reset",
    buttons=(TouchButton("Quench", Control.DOWN),),
)
