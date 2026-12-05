"""Minesweeper's spec for the shelf (its drawing is shared: :mod:`numbergoup.drawing.mines`)."""

from __future__ import annotations

from numbergoup.drawing.mines import draw, mines_left
from numbergoup.games.arcade.player import Player
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.mines import Level, Mines
from numbergoup.ui_qt.arcade.spec import GameSpec


def make(seed: int, variant: str, player: Player) -> Mines:
    """Return a new game at the difficulty ``variant`` (``player`` isn't used yet)."""
    del player
    return Mines(seed, Level.from_key(variant))


SPEC = GameSpec(
    Cabinet.MINES,
    make,
    draw,
    "Click to uncover  ·  right-click to flag  ·  click a number to clear round it",
    ready="",
    variants=tuple((level.key, level.label) for level in Level),
    counter="MINES LEFT",
    shown=mines_left,
    over_banner=False,
)
