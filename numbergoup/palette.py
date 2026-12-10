"""Number Go Up's colours: the Tavern by Lamplight themes, and rarity and stat colours.

Every theme is lit the same way, by an amber lamp: warm text, an amber accent and
the same status colours. What changes is the base the light falls on (oak, midnight,
forest, wine or slate) and whether it's night (Lamplight, dark) or day (Parchment,
light). The :class:`~sketchkit.palette.Palette` they fill in is sketchkit's.

Pure data and string helpers, so the UI (``ui_qt``, ``ui_mobile``) and tools can use them.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from sketchkit.palette import Palette, mix

from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill


class Base(str, Enum):
    """The colour a theme's surfaces are made of, under the same lamplight."""

    OAK = "oak"
    MIDNIGHT = "midnight"
    FOREST = "forest"
    WINE = "wine"
    SLATE = "slate"

    @property
    def label(self) -> str:
        """Return the base's name as people see it."""
        return self.value.capitalize()

    @property
    def blurb(self) -> str:
        """Return a few words on the base's feel."""
        return _BLURBS[self]


_BLURBS = {
    Base.OAK: "Warm tavern wood",
    Base.MIDNIGHT: "Night beyond the window",
    Base.FOREST: "A lodge among the pines",
    Base.WINE: "A velvet cellar booth",
    Base.SLATE: "Plain, quiet stone",
}

DEFAULT_BASE = Base.MIDNIGHT


@dataclass(frozen=True)
class _Surfaces:
    """A base's surfaces in one light: the window, panels, pop-ups, wells and outlines."""

    bg: str
    surface: str
    raised: str
    field: str
    border: str


_NIGHT = {  # Lamplight: the dark themes
    Base.OAK: _Surfaces("#130E0A", "#1F1712", "#2A1F17", "#17110D", "#3A2C21"),
    Base.MIDNIGHT: _Surfaces("#0B0F17", "#141A25", "#1D2534", "#0F141D", "#2B3446"),
    Base.FOREST: _Surfaces("#0A110D", "#121C16", "#1A271F", "#0E1611", "#2A3A30"),
    Base.WINE: _Surfaces("#140A0D", "#201116", "#2C1820", "#180D11", "#3E2530"),
    Base.SLATE: _Surfaces("#111111", "#1A1918", "#242220", "#151413", "#353230"),
}
_DAY = {  # Parchment: the light themes
    Base.OAK: _Surfaces("#EDE1CC", "#F7EFE1", "#FDF8EE", "#F1E7D6", "#D9C8AE"),
    Base.MIDNIGHT: _Surfaces("#DFE2E8", "#F2F3F6", "#FBFBFD", "#E8EAEF", "#C8CDD8"),
    Base.FOREST: _Surfaces("#E1E4D3", "#EEF0E3", "#F9FAF2", "#E6E9DA", "#C9CFB6"),
    Base.WINE: _Surfaces("#EBDCD8", "#F6EBE8", "#FDF7F5", "#F0E3E0", "#D9C1BB"),
    Base.SLATE: _Surfaces("#E4E2DF", "#F0EEEB", "#FAF9F7", "#E9E7E3", "#CFCBC5"),
}

_LAMP = "#F2A541"  # the lamp's amber, as a fill at night
_LAMP_DAY = "#A9590B"  # deep amber, as a fill by day (white text on it stays readable)


def _night(base: Base) -> Palette:
    s = _NIGHT[base]
    return Palette(
        name=f"{base.value}-dark",
        bg=s.bg,
        surface=s.surface,
        raised=s.raised,
        field=s.field,
        track=s.field,
        border=s.border,
        shadow=mix(s.bg, "#000000", 0.6),
        text="#F4E7D4",
        muted="#CDB89C",
        faint=mix(s.border, "#CDB89C", 0.35),
        hover=mix(s.surface, _LAMP, 0.08),
        primary=_LAMP,
        primary_hover="#F6B866",
        on_primary="#2A1806",
        primary_soft=mix(s.surface, _LAMP, 0.2),
        green="#34D399",
        amber="#FBBF24",
        purple="#C4A5FB",
        red="#F87C7C",
    )


def _day(base: Base) -> Palette:
    s = _DAY[base]
    return Palette(
        name=f"{base.value}-light",
        bg=s.bg,
        surface=s.surface,
        raised=s.raised,
        field=s.field,
        track=mix(s.field, s.border, 0.4),
        border=s.border,
        shadow=mix(s.bg, "#5C3C1C", 0.18),
        text="#2B1D12",
        muted="#5E4834",
        faint=mix(s.border, "#5E4834", 0.3),
        hover=mix(s.surface, _LAMP_DAY, 0.07),
        primary=_LAMP_DAY,
        primary_hover="#8F4A07",
        on_primary="#FFFFFF",
        primary_soft=mix(s.surface, _LAMP_DAY, 0.14),
        green="#04694C",
        amber="#97440A",
        purple="#6324C9",
        red="#B21B1B",
    )


THEMES: dict[tuple[Base, bool], Palette] = {
    (base, dark): (_night(base) if dark else _day(base)) for base in Base for dark in (True, False)
}
"""Every theme, by its base and whether it's the dark one."""


def theme(base: Base, *, dark: bool) -> Palette:
    """Return the palette for ``base`` at night (``dark``) or by day."""
    return THEMES[(base, dark)]


THEME_SETTING = "theme"
"""The stored setting for night or day: ``"dark"`` or ``"light"`` (stays on the device)."""
BASE_SETTING = "theme.base"
"""The stored setting for the base: a :class:`Base` value (stays on the device)."""


def base_named(value: object) -> Base:
    """Return the base a stored setting names, or the default for anything else."""
    try:
        return Base(value)
    except ValueError:
        return DEFAULT_BASE


def base_of(palette: Palette) -> Base:
    """Return the base ``palette`` is made of (the default for a palette not made here)."""
    return base_named(palette.name.rsplit("-", 1)[0])


def is_light(palette: Palette) -> bool:
    """Return whether ``palette`` is a day (Parchment, light) theme."""
    return palette.name.endswith("-light")


LIGHT = theme(DEFAULT_BASE, dark=False)
"""The default day theme, for windows shown before a profile is open."""
DARK = theme(DEFAULT_BASE, dark=True)
"""The default night theme."""


def tint(colour: str, palette: Palette) -> str:
    """Return a soft background version of a status colour."""
    return mix(palette.surface, colour, 0.14 if is_light(palette) else 0.22)


def rarity_colour(rarity: Rarity, palette: Palette) -> str:
    """Return the classic loot colour for a rarity, tuned to stay readable."""
    light = is_light(palette)
    return {
        Rarity.COMMON: "#655B4C" if light else "#CFC4B4",
        Rarity.UNCOMMON: "#0E6A20" if light else "#3FDD5C",
        Rarity.RARE: "#005AB1" if light else "#3D9BFF",
        Rarity.EPIC: "#8529C8" if light else "#B866F5",
        Rarity.LEGENDARY: "#954700" if light else "#FF8C1A",
    }[rarity]


def stat_colour(skill: Skill, palette: Palette) -> str:
    """Return a stat's own colour, for its emblem and its level."""
    light = is_light(palette)
    return {
        Skill.MIGHT: "#B11D1D" if light else "#F87171",
        Skill.VIGOUR: "#AB1D5C" if light else "#F472B6",
        Skill.WITS: "#1F53C5" if light else "#60A5FA",
        Skill.HEARTH: "#A3370A" if light else "#FB923C",
        Skill.SPIRIT: "#7034D5" if light else "#A78BFA",
        Skill.KINSHIP: "#0D6861" if light else "#2DD4BF",
    }[skill]
