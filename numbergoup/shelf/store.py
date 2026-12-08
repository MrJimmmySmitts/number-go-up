"""The Storefront's specs: Arcane Supplies (its own game, imported), in the app's cabinet.

The rules, the drawing and the help are Arcane Supplies'
(:data:`arcanesupplies.spec.SPEC`, and :data:`~arcanesupplies.spec.PHONE` upright for
the phone); the app keeps the Storefront's cabinet (its key, so the scores noted
before stay its; its name is Arcane Supplies now), and brings its own shopkeeper:
the character's level, rather than the game's own progress. The old shop is the
Classic variant, so the Storefront's earlier games, noted with none, count as its
(:data:`numbergoup.games.arcade.scores.FIRST_VARIANT`). Neither earns prizes yet.
No toolkit.
"""

from __future__ import annotations

from dataclasses import replace

from arcadeshell.spec import GameSpec
from arcanesupplies.classic.store import Store
from arcanesupplies.modes import CLASSIC, WEEK
from arcanesupplies.modes import make as make_shop
from arcanesupplies.shopkeeper import Shopkeeper
from arcanesupplies.spec import PHONE as SHOP_UPRIGHT
from arcanesupplies.spec import SPEC as SHOP
from arcanesupplies.week.game import Week

from numbergoup.games.arcade.player import Player
from numbergoup.games.cabinets import Cabinet
from numbergoup.shelf.named import named


def shopkeeper_of(player: Player) -> Shopkeeper:
    """Return who keeps the shop: the character's level."""
    return Shopkeeper(level=player.level)


def _mode(variant: str) -> str:
    return CLASSIC if variant == CLASSIC else WEEK


def make(seed: int, variant: str, player: Player | None = None) -> Store | Week:
    """Return a new game of ``variant`` (the Week for anything but the classic), laid out wide."""
    return make_shop(seed, _mode(variant), shopkeeper_of(player or Player()))


def make_tall(seed: int, variant: str, player: Player | None = None) -> Store | Week:
    """Return a new game of ``variant``, laid out upright for the phone."""
    return make_shop(seed, _mode(variant), shopkeeper_of(player or Player()), tall=True)


TOUCH_HELP = (
    *SHOP.touch_help[:-1],
    "Your character's level opens more shelves (at levels 3, 5 and 7) and dearer wares.",
)
"""How to play, on the phone: Arcane Supplies', with the app's level."""

SPEC: GameSpec[Store | Week] = replace(
    SHOP, **named(Cabinet.STORE), make=make, touch_help=TOUCH_HELP
)
"""Arcane Supplies, in the Storefront's cabinet: the Week first, the old shop as Classic."""
PHONE: GameSpec[Store | Week] = replace(
    SHOP_UPRIGHT, **named(Cabinet.STORE), make=make_tall, touch_help=TOUCH_HELP
)
"""The same, upright, to fill a phone held the usual way."""
