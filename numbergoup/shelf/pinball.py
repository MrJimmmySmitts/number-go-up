"""Pinball's spec: Dungeon Delve (its own game, imported), in the app's cabinet (no toolkit).

The rules, the drawing, the keys and the buttons are Dungeon Delve's
(:data:`dungeondelve.spec.SPEC`); the app keeps Pinball's cabinet (its key, so the
scores noted before stay its; its name is Dungeon Delve now), and brings its own
delver: the character's level, rather than the game's own progress. The old table
is the Classic variant, so Pinball's earlier games, noted with none, count as its
(:data:`numbergoup.games.arcade.scores.FIRST_VARIANT`). Neither earns prizes yet.
"""

from __future__ import annotations

from dataclasses import replace

from arcadeshell.spec import GameSpec
from dungeondelve.classic import Pinball
from dungeondelve.delve.game import Delve
from dungeondelve.delver import Delver
from dungeondelve.modes import CLASSIC, DELVE
from dungeondelve.modes import make as make_delve
from dungeondelve.spec import SPEC as DELVE_SPEC

from numbergoup.games.arcade.player import Player
from numbergoup.games.cabinets import Cabinet
from numbergoup.shelf.named import named


def delver_of(player: Player) -> Delver:
    """Return the delver who goes down: the character's level."""
    return Delver(level=player.level)


def make(seed: int, variant: str, player: Player | None = None) -> Pinball | Delve:
    """Return a new game of ``variant`` (Delve for anything but the classic) for ``player``."""
    mode = CLASSIC if variant == CLASSIC else DELVE
    return make_delve(seed, mode, delver_of(player or Player()))


TOUCH_HELP = (
    *DELVE_SPEC.touch_help[:-1],
    "Your character's level helps: a ball saver after each launch, easier quests, and at"
    " level 8 a fourth ball.",
)
"""How to play, on the phone: Dungeon Delve's, with the app's level."""

SPEC: GameSpec[Pinball | Delve] = replace(
    DELVE_SPEC, **named(Cabinet.PINBALL), make=make, touch_help=TOUCH_HELP
)
"""Dungeon Delve, in Pinball's cabinet: Delve first, the old table as Classic."""
