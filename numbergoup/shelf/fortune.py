"""The Fortune Teller's specs: the game of its own, imported, in the app's cabinet (no toolkit).

The rules, the drawing and the help are the game's (:data:`fortuneteller.spec.SPEC`, and
:data:`~fortuneteller.spec.PHONE` upright for the phone); the app brings its cabinet and
the teller: the character's level, which opens card backs, and the back picked, which stays
on the device (:data:`BACK_SETTING`). It earns no prizes.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from arcadeshell.spec import GameSpec
from fortuneteller.embed import PHONE as FORTUNE_UPRIGHT
from fortuneteller.embed import SPEC as FORTUNE
from fortuneteller.embed import Reading, Teller
from fortuneteller.embed import make as make_reading
from fortuneteller.embed import make_upright as make_reading_upright

from numbergoup.games.arcade.player import Player
from numbergoup.games.cabinets import Cabinet
from numbergoup.shelf.named import named

BACK_SETTING = "arcade.fortune.back"
"""The stored setting: the key of the card back picked (stays on the device)."""


def teller_of(level: int, back: object, keep: Callable[[str], None]) -> Teller:
    """Return who's at the table at the character's ``level``.

    ``back`` is the stored setting: one the game hasn't got, or that isn't open yet, plays
    as the first. ``keep`` stores a new pick.
    """
    return Teller(level=level, back=str(back), keep=keep)


def _teller(player: Player | Teller | None) -> Teller:
    """Return the keepers' teller (a plain player has nowhere to keep a back)."""
    if isinstance(player, Teller):
        return player
    return Teller(level=(player or Player()).level)


def make(seed: int, variant: str, player: Player | Teller | None = None) -> Reading:
    """Return a new deal of the solitaire ``variant``, laid out wide."""
    return make_reading(seed, variant, _teller(player))


def make_upright(seed: int, variant: str, player: Player | Teller | None = None) -> Reading:
    """Return a new deal of the solitaire ``variant``, laid out upright for the phone."""
    return make_reading_upright(seed, variant, _teller(player))


TOUCH_HELP = (
    *FORTUNE.touch_help[:-1],
    "Your character's level opens new card backs. Tap Cards to change them.",
)
"""How to play, on the phone: the game's, with the app's level."""

SPEC: GameSpec[Reading] = replace(
    FORTUNE, **named(Cabinet.FORTUNE), make=make, touch_help=TOUCH_HELP
)
"""The Fortune Teller, in its cabinet: the table laid out wide."""
PHONE: GameSpec[Reading] = replace(
    FORTUNE_UPRIGHT, **named(Cabinet.FORTUNE), make=make_upright, touch_help=TOUCH_HELP
)
"""The same, upright, to fill a phone held the usual way."""
