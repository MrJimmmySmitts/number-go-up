"""How the Forge looks and reads: metal icons and the words for strikes and pieces."""

from __future__ import annotations

from numbergoup.games.forge import HIT, MISS, SWEET, Metal, Quality
from numbergoup.ui_qt.games.taproom.look import fittings_text

FORGE_ICON = "\N{HAMMER AND PICK}"
METAL_ICONS = {
    Metal.IRON: "\N{PICK}",
    Metal.STEEL: "\N{CROSSED SWORDS}",
    Metal.MITHRIL: "\N{GEM STONE}",
}
STRIKE_WORDS = {SWEET: "Perfect!", HIT: "Hit", MISS: "Miss"}
STRIKE_STATES = {SWEET: "sweet", HIT: "hit", MISS: "miss"}


def metal_text(metal: Metal) -> str:
    """Return what working a metal is like."""
    least = metal.worth * Quality.ROUGH.multiplier
    most = metal.worth * Quality.MASTERWORK.multiplier
    return (
        f"{metal.label}: the marker sweeps {metal.speed:g} times a second;"
        f" each piece makes {least} to {most} fittings."
    )


def piece_text(metal: Metal, quality: Quality, fittings: int) -> str:
    """Return what a kept piece made, such as ``A fine iron piece: 🔩 2 fittings``."""
    return f"A {quality.label.lower()} {metal.label.lower()} piece: {fittings_text(fittings)}."
