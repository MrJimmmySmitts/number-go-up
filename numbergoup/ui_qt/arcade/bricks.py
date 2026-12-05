"""Brick Breaker's spec for the shelf (its drawing is shared: :mod:`numbergoup.drawing.bricks`)."""

from __future__ import annotations

from numbergoup.drawing.bricks import BANNER_AT, draw, waiting
from numbergoup.games.bricks import Bricks
from numbergoup.games.cabinets import Cabinet
from numbergoup.ui_qt.arcade.spec import GameSpec

SPEC = GameSpec(
    Cabinet.BRICKS,
    lambda seed, _variant, _player: Bricks(seed),
    draw,
    "Arrow keys, A and D, or the mouse move the paddle  ·  Enter, ↑ or a click serves",
    ready="Press Enter or ↑, or click, to serve",
    waiting=waiting,
    follows_mouse=True,
    banner_at=BANNER_AT,
)
