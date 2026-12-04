"""Every game that's been built, by cabinet. A cabinet not on the shelf says it's coming."""

from __future__ import annotations

from typing import Any

from numbergoup.games.cabinets import Cabinet
from numbergoup.ui_qt.arcade import bricks, mines, pinball, snake
from numbergoup.ui_qt.arcade.spec import GameSpec

SHELF: dict[Cabinet, GameSpec[Any]] = {
    Cabinet.SNAKE: snake.SPEC,
    Cabinet.MINES: mines.SPEC,
    Cabinet.BRICKS: bricks.SPEC,
    Cabinet.PINBALL: pinball.SPEC,
}
"""The built games' specs; each phase of the games' redo adds one."""
COMING = "Coming soon"


def spec_for(cabinet: Cabinet) -> GameSpec[Any] | None:
    """Return ``cabinet``'s game, or ``None`` if it hasn't been built yet."""
    return SHELF.get(cabinet)
