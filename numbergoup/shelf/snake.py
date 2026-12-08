"""Snake's spec: Expeditions (its own game, imported), in the app's cabinet (no toolkit).

The rules, the drawing, the keys and the arrows are Expeditions'
(:data:`expeditions.spec.SPEC`); the app keeps Snake's cabinet (its key, so the
scores noted before stay its; its name is Expeditions now), and brings its own
party: the character's level, rather than the game's own progress, and the
cosmetics worn as the outfit. Explore keeps the key Snake's levels had
(:data:`EXPLORE`), so their bests are its own; each new ring and each chest
opened earns a prize box.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace

from arcadeshell.spec import GameSpec
from expeditions.classic import Snake
from expeditions.modes import CLASSIC, boxes_earned
from expeditions.modes import EXPLORE as OWN_EXPLORE
from expeditions.modes import make as make_expedition
from expeditions.outfit import Outfit
from expeditions.party import Party
from expeditions.spec import SPEC as EXPEDITIONS_SPEC
from expeditions.wild.expedition import Expedition

from numbergoup.games.arcade.player import Player
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.prizes.catalogue import Cosmetic, Slot
from numbergoup.shelf.named import named

EXPLORE = "levels"  # the levels' key, so their bests carry over
MODES = ((EXPLORE, "Explore"), (CLASSIC, "Classic"))
"""(key, name) for each variant, Explore first: Expeditions' modes, in the app's keys."""


def outfit_of(worn: Mapping[Slot, Cosmetic]) -> Outfit:
    """Return the party's outfit: the colour of each of Snake's cosmetics worn."""

    def colour(slot: Slot) -> str | None:
        return worn[slot].colour if slot in worn else None

    return Outfit(
        party=colour(Slot.BODY),
        leader=colour(Slot.HEAD),
        rations=colour(Slot.APPLE),
        ground=colour(Slot.BOARD),
        trail=colour(Slot.TRAIL),
        fall=colour(Slot.CRASH),
    )


def party_of(player: Player) -> Party:
    """Return the party that sets out: the character's level, in what they wear."""
    return Party(level=player.level, outfit=outfit_of(player.worn))


def make(seed: int, variant: str, player: Player | None = None) -> Snake | Expedition:
    """Return a new game of ``variant`` (Explore for anything but the classic) for ``player``."""
    mode = CLASSIC if variant == CLASSIC else OWN_EXPLORE
    return make_expedition(seed, mode, party_of(player or Player()))


TOUCH_HELP = (
    *EXPEDITIONS_SPEC.touch_help[:-1],
    "Your character's level makes the party stronger, and each new ring and each chest"
    " opened earns a prize box.",
)
"""How to play, on the phone: Expeditions', with the app's level and prizes."""

SPEC: GameSpec[Snake | Expedition] = replace(
    EXPEDITIONS_SPEC,
    **named(Cabinet.SNAKE),
    make=make,
    variants=MODES,
    prizes=boxes_earned,
    touch_help=TOUCH_HELP,
)
"""Expeditions, in Snake's cabinet: a box for each new ring and each chest."""
