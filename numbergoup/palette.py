"""Colours shared by every UI: light and dark palettes, and rarity and skill colours.

Pure data and string helpers, so any toolkit (Tk now, Qt in ``ui_qt``) can use them.
"""

from __future__ import annotations

from dataclasses import dataclass

from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill


@dataclass(frozen=True)
class Palette:
    """Colours for one theme, from the EduPortal design system."""

    name: str
    bg: str
    surface: str
    raised: str
    field: str
    track: str
    border: str
    shadow: str
    text: str
    muted: str
    faint: str
    hover: str
    primary: str
    primary_hover: str
    on_primary: str
    primary_soft: str
    green: str
    amber: str
    purple: str
    red: str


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


def mix(base: str, other: str, amount: float) -> str:
    """Return ``base`` blended toward ``other`` by ``amount`` (0 to 1)."""
    start = [int(base[index : index + 2], 16) for index in (1, 3, 5)]
    end = [int(other[index : index + 2], 16) for index in (1, 3, 5)]
    return "#" + "".join(
        f"{round(low + (high - low) * amount):02X}" for low, high in zip(start, end, strict=True)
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


def skill_colour(skill: Skill, palette: Palette) -> str:
    """Return the colour that marks a skill."""
    light = palette is LIGHT
    return {
        Skill.STRENGTH: palette.red,
        Skill.DEXTERITY: palette.amber,
        Skill.CONSTITUTION: palette.green,
        Skill.INTELLIGENCE: palette.primary,
        Skill.WISDOM: palette.purple,
        Skill.CHARISMA: "#DB2777" if light else "#F472B6",
    }[skill]
