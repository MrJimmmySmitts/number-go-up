"""Brick Breaker's spec for the shelf: the classic and the forge (drawn by numbergoup.drawing)."""

from __future__ import annotations

from numbergoup.drawing.bricks import BANNER_AT
from numbergoup.drawing.forge import draw_bricks, waiting
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.forge.modes import MODES, boxes_earned, make
from numbergoup.ui_qt.arcade.spec import GameSpec

SPEC = GameSpec(
    Cabinet.BRICKS,
    make,
    draw_bricks,
    "Arrow keys, A and D, or the mouse move the paddle  ·  Enter, ↑ or a click serves"
    "  ·  At the forge, ↓ or S quenches a hot ball",
    ready="Press Enter or ↑, or click, to serve",
    waiting=waiting,
    follows_mouse=True,
    banner_at=BANNER_AT,
    variants=MODES,
    prizes=boxes_earned,
)
