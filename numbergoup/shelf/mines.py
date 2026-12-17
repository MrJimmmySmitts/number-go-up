"""Magical Locks' spec: its own game, imported, in Minesweeper's cabinet (no toolkit).

The rules, the drawing, the clicks and the taps are Magical Locks'
(:data:`magicallocks.spec.SPEC`); the app keeps Minesweeper's cabinet (its key,
so the fastest times noted before stay its; its name is Magical Locks now), and
brings its own arcanist: the locks won, counted by size and mode from every synced
game, so each size opens once the one before it has been won enough times, and a
size won before stays open. The Tutorial comes first in its list, as in the game.

A variant is a size and a mode joined (``"vault.zen"``); Hardcore's is the size's
key alone, so the games played before there were modes count as Hardcore's.
"""

from __future__ import annotations

from dataclasses import replace

from arcadeshell.spec import GameSpec
from magicallocks.arcanist import Arcanist
from magicallocks.lessons import lesson_of
from magicallocks.levels import make_lock
from magicallocks.lock import Lock
from magicallocks.spec import SPEC as LOCKS_SPEC

from numbergoup.games.arcade.player import Player
from numbergoup.games.cabinets import Cabinet
from numbergoup.shelf.named import named


def arcanist_of(player: Player) -> Arcanist:
    """Return the arcanist: the locks the player has won, by size and mode."""
    return Arcanist(dict(player.wins))


def make(seed: int, variant: str, player: Player | None = None) -> Lock:
    """Return a new lock of ``variant`` (a size and mode) for ``player`` (closed if not open)."""
    return make_lock(seed, variant, arcanist_of(player or Player()))


def lesson_text(variant: str, *, won: bool) -> str | None:
    """Return what to say when a lesson of ``variant`` ends (``None``: it's a lock, not one).

    A lesson is practice: it's noted nowhere (no records, nothing earned), so the
    keepers say this in place of noting it.
    """
    lesson = lesson_of(variant)
    if lesson is None:
        return None
    return lesson.done if won else ""


SPEC: GameSpec[Lock] = replace(LOCKS_SPEC, **named(Cabinet.MINES), make=make)
"""Magical Locks, in Minesweeper's cabinet."""
