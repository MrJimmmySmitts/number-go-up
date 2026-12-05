"""What of the open world is on screen: a board-sized view that follows the head (no toolkit).

The view is the classic's board, 24 by 16 cells, and is given by its top left
cell. It moves only when the head comes within :data:`MARGIN_ACROSS` cells of a
side or :data:`MARGIN_DOWN` of the top or bottom, and then just enough to keep
it there: a little slack, so it doesn't jolt on every turn, and always room to
see what's coming.
"""

from __future__ import annotations

from numbergoup.games.snake import COLUMNS, ROWS
from numbergoup.games.snake_levels.things import Cell

MARGIN_ACROSS = 7
MARGIN_DOWN = 5


def centred(cell: Cell) -> Cell:
    """Return the view with ``cell`` in its middle."""
    x, y = cell
    return x - COLUMNS // 2, y - ROWS // 2


def follow(view: Cell, head: Cell) -> Cell:
    """Return ``view`` moved just enough to keep ``head`` its margins from the edges."""
    left, top = view
    x, y = head
    left = min(max(left, x - (COLUMNS - 1 - MARGIN_ACROSS)), x - MARGIN_ACROSS)
    top = min(max(top, y - (ROWS - 1 - MARGIN_DOWN)), y - MARGIN_DOWN)
    return left, top


def in_view(view: Cell, cell: Cell) -> bool:
    """Return whether ``cell`` is in ``view``."""
    return 0 <= cell[0] - view[0] < COLUMNS and 0 <= cell[1] - view[1] < ROWS
