"""Every game that's been built, by cabinet. A cabinet not built yet says it's coming.

Most games are arcade games, each a :class:`GameSpec` on the shelf; a game with a
page of its own (the Garden Shed) is listed in :data:`OWN_PAGES`.
"""

from __future__ import annotations

from typing import Any

from numbergoup.games.cabinets import Cabinet
from numbergoup.ui_qt.arcade import bricks, mines, pinball, snake, store
from numbergoup.ui_qt.arcade.spec import GameSpec

SHELF: dict[Cabinet, GameSpec[Any]] = {
    Cabinet.SNAKE: snake.SPEC,
    Cabinet.MINES: mines.SPEC,
    Cabinet.BRICKS: bricks.SPEC,
    Cabinet.PINBALL: pinball.SPEC,
    Cabinet.STORE: store.SPEC,
}
"""The built games' specs; each phase of the games' redo adds one."""
OWN_PAGES = frozenset({Cabinet.SHED})
"""The built games that have a page of their own rather than an arcade spec."""
COMING = "Coming soon"


def spec_for(cabinet: Cabinet) -> GameSpec[Any] | None:
    """Return ``cabinet``'s game, or ``None`` if it hasn't been built yet."""
    return SHELF.get(cabinet)


def built(cabinet: Cabinet) -> bool:
    """Return whether ``cabinet``'s game has been built."""
    return cabinet in SHELF or cabinet in OWN_PAGES
