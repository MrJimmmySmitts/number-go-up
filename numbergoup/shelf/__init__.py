"""Every game that's been built, by cabinet, for the desktop and the phone (no toolkit).

Each arcade game is one :class:`~arcadeshell.spec.GameSpec`, with its own
module here, which both screens read (arcadeshell's Qt and Flet back ends): the
rules and drawing come from a game of its own that it imports (Expeditions, Magical
Locks, The Forge, Dungeon Delve, Arcane Supplies, The Princess' Tower, The Fortune
Teller), and the app brings its cabinet and the character. A game with a page of its own
(the Greenhouse) is in :data:`OWN_PAGES`. A spec's ``key`` is its cabinet's.
"""

from __future__ import annotations

from typing import Any

from arcadekit.core import ArcadeGame
from arcadeshell.spec import GameSpec
from magicallocks.embed import practice_text as locks_practice

from numbergoup.games.cabinets import Cabinet
from numbergoup.shelf.bricks import SPEC as BRICKS
from numbergoup.shelf.fortune import PHONE as FORTUNE_UPRIGHT
from numbergoup.shelf.fortune import SPEC as FORTUNE
from numbergoup.shelf.mines import SPEC as MINES
from numbergoup.shelf.pinball import SPEC as PINBALL
from numbergoup.shelf.snake import SPEC as SNAKE
from numbergoup.shelf.store import PHONE as STORE_UPRIGHT
from numbergoup.shelf.store import SPEC as STORE
from numbergoup.shelf.tower import PHONE as TOWER_UPRIGHT
from numbergoup.shelf.tower import SPEC as TOWER

SHELF: dict[Cabinet, GameSpec[Any]] = {
    Cabinet.SNAKE: SNAKE,
    Cabinet.MINES: MINES,
    Cabinet.BRICKS: BRICKS,
    Cabinet.PINBALL: PINBALL,
    Cabinet.STORE: STORE,
    Cabinet.TOWER: TOWER,
    Cabinet.FORTUNE: FORTUNE,
}
"""The built arcade games, as the desktop plays them."""
PHONE_SHELF: dict[Cabinet, GameSpec[Any]] = {
    **SHELF,
    Cabinet.STORE: STORE_UPRIGHT,
    Cabinet.TOWER: TOWER_UPRIGHT,
    Cabinet.FORTUNE: FORTUNE_UPRIGHT,
}
"""The same games as the phone plays them (the shop, the tower and the cards stand upright)."""
OWN_PAGES = frozenset({Cabinet.SHED})
"""The built games that have a page (or phone screen) of their own rather than a spec."""
COMING = "Coming soon"


def spec_for(cabinet: Cabinet) -> GameSpec[Any] | None:
    """Return ``cabinet``'s game on the desktop (``None``: not built, or a page of its own)."""
    return SHELF.get(cabinet)


def phone_spec_for(cabinet: Cabinet) -> GameSpec[Any] | None:
    """Return ``cabinet``'s game on the phone (``None``: not built, or a screen of its own)."""
    return PHONE_SHELF.get(cabinet)


def built(cabinet: Cabinet) -> bool:
    """Return whether ``cabinet``'s game has been built (and plays on both)."""
    return cabinet in SHELF or cabinet in OWN_PAGES


def practice_text(spec: GameSpec[Any], variant: str, game: ArcadeGame) -> str | None:
    """Return what to say when ``game``, if it's only practice, ends: it's noted nowhere.

    ``None``: it isn't practice (Magical Locks' lessons are, and for now
    its runs of The Hourglass), so the game is noted.
    """
    return locks_practice(variant, game) if spec.key == MINES.key else None


def cabinet_of(spec: GameSpec[Any]) -> Cabinet:
    """Return the cabinet ``spec`` is the game of."""
    cabinet = Cabinet.from_key(spec.key)
    if cabinet is None:
        raise KeyError(f"no cabinet for the game {spec.key!r}")
    return cabinet
