"""The Storefront's spec for the shelf (its drawing is shared: :mod:`numbergoup.drawing.store`)."""

from __future__ import annotations

from numbergoup.drawing.store import BANNER_AT, draw
from numbergoup.games.arcade.player import Player
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.store import Store
from numbergoup.ui_qt.arcade.spec import GameSpec


def make(seed: int, variant: str, player: Player) -> Store:
    """Return a new day (the shop has no variants; ``player`` isn't used yet)."""
    del variant, player
    return Store(seed)


SPEC = GameSpec(
    Cabinet.STORE,
    make,
    draw,
    "Click a shelf to sell the customer what they want  ·  Haggle asks for more (too much and"
    " they leave)  ·  Order restocks  ·  keys: ← → pick a shelf, Enter sells, ↑ haggles,"
    " ↓ orders, X turns away",
    ready="Click or press Enter to open the shop",
    counter="MADE",
    over_banner=False,
    banner_at=BANNER_AT,
)
