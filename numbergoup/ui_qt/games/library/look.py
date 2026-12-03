"""How the Library looks and reads: tome icons and the words for solves."""

from __future__ import annotations

from numbergoup.games.library import Tome
from numbergoup.ui_qt.games.taproom.look import blueprints_text

LIBRARY_ICON = "\N{BOOKS}"
TOME_ICONS = {
    Tome.PRIMER: "\N{GREEN BOOK}",
    Tome.TREATISE: "\N{BLUE BOOK}",
    Tome.CODEX: "\N{ORANGE BOOK}",
}
TILE_SIZES = {3: 84, 4: 68, 5: 56}  # a block's side in pixels, by board size


def tome_text(tome: Tome) -> str:
    """Return what a tome's puzzles are like."""
    return (
        f"{tome.label}: {tome.size}×{tome.size} blocks;"
        f" each solve makes {blueprints_text(tome.blueprints)}."
    )


def moves_text(moves: int) -> str:
    """Return a count of moves, such as ``1 move`` or ``31 moves``."""
    return f"{moves} move{'' if moves == 1 else 's'}"


def solve_text(tome: Tome, moves: int, blueprints: int) -> str:
    """Return what a kept solve made, such as ``Primer solved in 31 moves: 📜 1 blueprint``."""
    made = blueprints_text(blueprints)
    return f"{tome.label} solved in {moves_text(moves)}: {made}."
