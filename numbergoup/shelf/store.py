"""The Storefront's specs: the shop laid out wide on the desktop, and upright on the phone."""

from __future__ import annotations

from dataclasses import replace

from arcadeshell.spec import GameSpec

from numbergoup.drawing.store import BANNER_AT, draw
from numbergoup.games.arcade.player import Player
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.store import Store
from numbergoup.games.store_layout import TALL
from numbergoup.shelf.named import named


def make(seed: int, variant: str, player: Player) -> Store:
    """Return a new day (the shop has no variants; ``player`` isn't used yet)."""
    del variant, player
    return Store(seed)


def make_tall(seed: int, variant: str, player: Player) -> Store:
    """Return a new day at the shop, laid out upright for the phone."""
    del variant, player
    return Store(seed, TALL)


SPEC = GameSpec(
    **named(Cabinet.STORE),
    make=make,
    draw=draw,
    ready="Click or press Enter to open the shop",
    counter="MADE",
    over_banner=False,
    banner_at=BANNER_AT,
    controls="Click a shelf to sell the customer what they want  ·  Haggle asks for more (too"
    " much and they leave)  ·  Order restocks  ·  keys: ← → pick a shelf, Enter sells, ↑"
    " haggles, ↓ orders, X turns away",
    touch_help=(
        "Tap the shelf with what the customer at the front wants, to sell it at their offer.",
        "Haggle asks for more; push past their limit and they leave without buying.",
        "Order restocks a shelf: the crate is paid for now and arrives a few seconds later.",
        "Turn away a customer whose good has run out. Anyone kept waiting too long walks out,"
        " costing a star.",
    ),
    touch_ready="Tap to open the shop",
    taps=True,
)
PHONE = replace(SPEC, make=make_tall, banner_at=TALL.banner_at)
"""The shop upright, to fill a phone held the usual way."""
