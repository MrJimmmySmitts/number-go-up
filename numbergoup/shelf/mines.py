"""Magical Locks' spec: its own game, imported, in Minesweeper's cabinet (no toolkit).

The rules, the drawing, the clicks and the taps are Magical Locks'
(:data:`magicallocks.spec.SPEC`); the app keeps Minesweeper's cabinet (its key,
so the fastest times noted before stay its; its name is Magical Locks now), and
brings its own arcanist: where their vaults and unlocks are kept, and the controls
they play with (:mod:`numbergoup.shelf.locks_controls`). As in the game, a new player
starts at the Tutorial, and from then on at The Vault until they pick another.

A variant is a size and a mode joined (``"vault.zen"``); Hardcore's is the size's
key alone, so the games played before there were modes count as Hardcore's.
"""

from __future__ import annotations

from dataclasses import replace

from arcadeshell.spec import GameSpec, join_variant
from magicallocks.embed import SPEC as LOCKS_SPEC
from magicallocks.embed import Arcanist, Lock, Mode, lesson_of, make_lock

from numbergoup.games.arcade.player import Player
from numbergoup.games.cabinets import Cabinet
from numbergoup.shelf.named import named


def make(seed: int, variant: str, player: Player | Arcanist | None = None) -> Lock:
    """Return a new lock of ``variant`` (a size and mode) for ``player``.

    The keepers bring an :class:`~magicallocks.arcanist.Arcanist` with their vaults
    (:mod:`numbergoup.shelf.vaults`); a plain player has nowhere to keep one.
    """
    return make_lock(seed, variant, player if isinstance(player, Arcanist) else Arcanist())


SPEC: GameSpec[Lock] = replace(LOCKS_SPEC, **named(Cabinet.MINES), make=make)
"""Magical Locks, in Minesweeper's cabinet."""
VAULT = join_variant(LOCKS_SPEC.groups[0].first, Mode.STANDARD.key)
"""The Vault, in Standard: what's played unless something else was picked."""


def opens_next(variant: str, before: str) -> str:
    """Return what Magical Locks opens at next, after ``variant`` (``before``: what it was).

    A lesson is taken once, not come back to: after one it's what was picked before, or The
    Vault if that was nothing but a lesson.
    """
    if lesson_of(variant) is None:
        return variant
    return before if before and lesson_of(before) is None else VAULT
