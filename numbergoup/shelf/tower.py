"""The Princess' Tower's specs: the game of its own, imported, in the app's cabinet (no toolkit).

The rules, the drawing and the help are the game's (:data:`princesstower.spec.SPEC`, and
:data:`~princesstower.spec.PHONE` upright for the phone); the app brings its cabinet and
the princess: the character's level, rather than the game's own progress. It earns no
prizes yet.
"""

from __future__ import annotations

from dataclasses import replace

from arcadeshell.spec import GameSpec
from princesstower.embed import PHONE as TOWER_UPRIGHT
from princesstower.embed import SPEC as TOWER
from princesstower.embed import Princess, Siege
from princesstower.embed import make as make_siege
from princesstower.embed import make_upright as make_siege_upright

from numbergoup.games.arcade.player import Player
from numbergoup.games.cabinets import Cabinet
from numbergoup.shelf.named import named


def princess_of(player: Player) -> Princess:
    """Return who's in the tower: the princess, at the character's level."""
    return Princess(level=player.level)


def make(seed: int, variant: str, player: Player | None = None) -> Siege:
    """Return a new game on the grounds ``variant``, laid out wide."""
    return make_siege(seed, variant, princess_of(player or Player()))


def make_upright(seed: int, variant: str, player: Player | None = None) -> Siege:
    """Return a new game on the grounds ``variant``, laid out upright for the phone."""
    return make_siege_upright(seed, variant, princess_of(player or Player()))


TOUCH_HELP = (
    *TOWER.touch_help[:-1],
    "Hold thirty waves and they give up. Your character's level hatches dragons (Storm at"
    " 3, Hoard at 5), brings a little more coin to start, and at 7 a quicker roar.",
)
"""How to play, on the phone: the game's, with the app's level."""

SPEC: GameSpec[Siege] = replace(TOWER, **named(Cabinet.TOWER), make=make, touch_help=TOUCH_HELP)
"""The Princess' Tower, in its cabinet: the grounds laid out wide."""
PHONE: GameSpec[Siege] = replace(
    TOWER_UPRIGHT, **named(Cabinet.TOWER), make=make_upright, touch_help=TOUCH_HELP
)
"""The same, upright, to fill a phone held the usual way."""
