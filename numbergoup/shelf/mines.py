"""Minesweeper's spec, at each difficulty (rules and drawing from the app's own)."""

from __future__ import annotations

from arcadeshell.spec import GameSpec

from numbergoup.drawing.mines import draw, mines_left, overview
from numbergoup.games.arcade.player import Player
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.mines import Level, Mines
from numbergoup.shelf.named import named


def make(seed: int, variant: str, player: Player) -> Mines:
    """Return a new game at the difficulty ``variant`` (``player`` isn't used yet)."""
    del player
    return Mines(seed, Level.from_key(variant))


SPEC = GameSpec(
    **named(Cabinet.MINES),
    make=make,
    draw=draw,
    ready="",
    variants=tuple((level.key, level.label) for level in Level),
    counter="MINES LEFT",
    shown=mines_left,
    over_banner=False,
    controls="Click to uncover  ·  right-click to flag  ·  click a number to clear round it",
    touch_help=(
        "Tap a covered square to flag it; tap it again to take the flag off.",
        "Press and hold a covered square to uncover it.",
        "Tap a number to uncover the squares round it, once at least that many are flagged.",
        "Drag to move round the board, and pinch to zoom; the map shows where you are.",
        "Squares can be tapped once they're big enough: zoom in if it says so.",
    ),
    taps=True,
    tap_flags=True,
    zooms=True,
    overview=overview,
)
