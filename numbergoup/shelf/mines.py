"""Magical Locks' spec: its own game, imported, in Minesweeper's cabinet (no toolkit).

The rules, the drawing, the clicks and the taps are Magical Locks'
(:data:`magicallocks.spec.SPEC`); the app keeps Minesweeper's cabinet (its key,
so the fastest times noted before stay its; its name is Magical Locks now), and
brings its own arcanist: the character's level, and the sizes won before, in
any mode, which stay open whatever the level.

A variant is a size and a mode joined (``"vault.zen"``); Hardcore's is the size's
key alone, so the games played before there were modes count as Hardcore's.
"""

from __future__ import annotations

from dataclasses import replace

from arcadeshell.spec import GameSpec
from magicallocks.arcanist import Arcanist
from magicallocks.levels import make_lock
from magicallocks.lock import Lock
from magicallocks.spec import SPEC as LOCKS_SPEC

from numbergoup.games.arcade.player import Player
from numbergoup.games.cabinets import Cabinet
from numbergoup.shelf.named import named


def arcanist_of(player: Player) -> Arcanist:
    """Return the arcanist: the character's level, and the sizes they've won."""
    return Arcanist(player.level, player.won)


def make(seed: int, variant: str, player: Player | None = None) -> Lock:
    """Return a new lock of ``variant`` (a size and mode) for ``player`` (closed if not open)."""
    return make_lock(seed, variant, arcanist_of(player or Player()))


TOUCH_HELP = (
    *LOCKS_SPEC.touch_help[:-1],
    "Your character's level is the arcanist's: it opens bigger locks. A size you've opened,"
    " in any mode, stays open.",
)
"""How to play, on the phone: Magical Locks', with the character's level."""

SPEC: GameSpec[Lock] = replace(
    LOCKS_SPEC, **named(Cabinet.MINES), make=make, touch_help=TOUCH_HELP
)
"""Magical Locks, in Minesweeper's cabinet."""
