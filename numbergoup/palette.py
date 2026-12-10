"""Number Go Up's colours: its light and dark palettes, and rarity and stat colours.

The :class:`~sketchkit.palette.Palette` they fill in is sketchkit's.

Pure data and string helpers, so the UI (``ui_qt``) and any tools can use them.
"""

from __future__ import annotations

from sketchkit.palette import Palette, mix

from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill

LIGHT = Palette(
    name="light",
    bg="#EEF1F7",
    surface="#FFFFFF",
    raised="#FFFFFF",
    field="#F5F7FB",
    track="#E9EDF4",
    border="#DDE2EB",
    shadow="#DADFEA",
    text="#0D1117",
    muted="#5B6474",
    faint="#9AA2B1",
    hover="#F1F4FE",
    primary="#4361EE",
    primary_hover="#3651D4",
    on_primary="#FFFFFF",
    primary_soft="#E4E9FD",
    green="#047655",
    amber="#A84D08",
    purple="#6D28D9",
    red="#C62020",
)
DARK = Palette(
    name="dark",
    bg="#0D1117",
    surface="#161B22",
    raised="#222A35",
    field="#0F141B",
    track="#0F141B",
    border="#2A313B",
    shadow="#07090C",
    text="#E6EDF3",
    muted="#9BA3AF",
    faint="#4F5866",
    hover="#1D2533",
    primary="#4361EE",
    primary_hover="#5A75F2",
    on_primary="#FFFFFF",
    primary_soft="#1E2A5A",
    green="#10B981",
    amber="#F59E0B",
    purple="#B191F9",
    red="#F47C7C",
)


def tint(colour: str, palette: Palette) -> str:
    """Return a soft background version of a status colour."""
    return mix(palette.surface, colour, 0.14 if palette is LIGHT else 0.22)


def rarity_colour(rarity: Rarity, palette: Palette) -> str:
    """Return the classic loot colour for a rarity, tuned to stay readable."""
    light = palette is LIGHT
    return {
        Rarity.COMMON: "#666D7A" if light else "#C9CED6",
        Rarity.UNCOMMON: "#117E26" if light else "#3FDD5C",
        Rarity.RARE: "#006BD3" if light else "#3D9BFF",
        Rarity.EPIC: "#9B30E8" if light else "#B866F5",
        Rarity.LEGENDARY: "#AD5200" if light else "#FF8C1A",
    }[rarity]


def stat_colour(skill: Skill, palette: Palette) -> str:
    """Return a stat's own colour, for its emblem and its level."""
    light = palette is LIGHT
    return {
        Skill.MIGHT: "#D32222" if light else "#F87171",
        Skill.VIGOUR: "#CC226D" if light else "#F472B6",
        Skill.WITS: "#2563EB" if light else "#60A5FA",
        Skill.HEARTH: "#C2410C" if light else "#FB923C",
        Skill.SPIRIT: "#7C3AED" if light else "#A78BFA",
        Skill.KINSHIP: "#0F766E" if light else "#2DD4BF",
    }[skill]
