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
    green="#047857",
    amber="#B45309",
    purple="#6D28D9",
    red="#DC2626",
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
    muted="#8B949E",
    faint="#4F5866",
    hover="#1D2533",
    primary="#4361EE",
    primary_hover="#5A75F2",
    on_primary="#FFFFFF",
    primary_soft="#1E2A5A",
    green="#10B981",
    amber="#F59E0B",
    purple="#8B5CF6",
    red="#EF4444",
)


def tint(colour: str, palette: Palette) -> str:
    """Return a soft background version of a status colour."""
    return mix(palette.surface, colour, 0.14 if palette is LIGHT else 0.22)


def rarity_colour(rarity: Rarity, palette: Palette) -> str:
    """Return the classic loot colour for a rarity, tuned to stay readable."""
    light = palette is LIGHT
    return {
        Rarity.COMMON: "#6B7280" if light else "#C9CED6",
        Rarity.UNCOMMON: "#15A030" if light else "#3FDD5C",
        Rarity.RARE: "#0070DD" if light else "#3D9BFF",
        Rarity.EPIC: "#9B30E8" if light else "#B866F5",
        Rarity.LEGENDARY: "#E06A00" if light else "#FF8C1A",
    }[rarity]


def stat_colour(skill: Skill, palette: Palette) -> str:
    """Return a stat's own colour, for its emblem and its level."""
    light = palette is LIGHT
    return {
        Skill.MIGHT: "#DC2626" if light else "#F87171",
        Skill.VIGOUR: "#DB2777" if light else "#F472B6",
        Skill.WITS: "#2563EB" if light else "#60A5FA",
        Skill.HEARTH: "#C2410C" if light else "#FB923C",
        Skill.SPIRIT: "#7C3AED" if light else "#A78BFA",
        Skill.KINSHIP: "#0F766E" if light else "#2DD4BF",
    }[skill]
