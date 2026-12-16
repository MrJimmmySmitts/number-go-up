"""Number Go Up's colours: the banner themes, and rarity and stat colours.

A theme is two choices: a very dark, flat background, and a highlight colour that
the panels' banners, titles, buttons and bars glow in. Text, status, rarity and stat
colours are the same in every theme. The :class:`~sketchkit.palette.Palette` they
fill in is sketchkit's.

Pure data and string helpers, so the UI (``ui_qt``, ``ui_mobile``) and tools can use them.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from sketchkit.palette import Palette, mix

from numbergoup.domain.notes import NoteColour
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill


class Background(str, Enum):
    """A theme's background: the window, panels and cards, in flat steps of one dark tone."""

    MIDNIGHT = "midnight"
    ABYSS = "abyss"
    VIOLET = "violet"
    SEA = "sea"
    OBSIDIAN = "obsidian"

    @property
    def label(self) -> str:
        """Return the background's name as people see it."""
        return _BACKGROUND_LABELS[self]


class Highlight(str, Enum):
    """A theme's highlight: the colour its banners, titles, buttons and bars glow in."""

    GOLD = "gold"
    ARCANE = "arcane"
    MOONLIGHT = "moonlight"
    EMERALD = "emerald"
    EMBER = "ember"

    @property
    def label(self) -> str:
        """Return the highlight's name as people see it."""
        return self.value.capitalize()

    @property
    def colour(self) -> str:
        """Return the highlight's colour."""
        return _HIGHLIGHTS[self]


_BACKGROUND_LABELS = {
    Background.MIDNIGHT: "Midnight",
    Background.ABYSS: "Abyss",
    Background.VIOLET: "Deep violet",
    Background.SEA: "Deep sea",
    Background.OBSIDIAN: "Obsidian",
}

_HIGHLIGHTS = {
    Highlight.GOLD: "#E9B949",
    Highlight.ARCANE: "#A98BFF",
    Highlight.MOONLIGHT: "#8EC5FF",
    Highlight.EMERALD: "#4FD1A1",
    Highlight.EMBER: "#FF8A5B",
}

DEFAULT_BACKGROUND = Background.MIDNIGHT
DEFAULT_HIGHLIGHT = Highlight.GOLD


@dataclass(frozen=True)
class _Tones:
    """A background's flat tones: the window, panels and pop-ups or cards."""

    bg: str
    surface: str
    raised: str


_TONES = {
    Background.MIDNIGHT: _Tones("#05070D", "#0B101B", "#111827"),
    Background.ABYSS: _Tones("#040405", "#0A0A0D", "#111116"),
    Background.VIOLET: _Tones("#07050D", "#0E0B19", "#151125"),
    Background.SEA: _Tones("#03080A", "#091316", "#0E1B1F"),
    Background.OBSIDIAN: _Tones("#070605", "#0F0D0B", "#161311"),
}

_TEXT = "#EEE8DD"
_MUTED = "#B3AC9F"


def _theme(background: Background, highlight: Highlight) -> Palette:
    t = _TONES[background]
    light = highlight.colour
    border = mix(t.raised, light, 0.16)
    return Palette(
        name=f"{background.value}-{highlight.value}",
        bg=t.bg,
        surface=t.surface,
        raised=t.raised,
        field=mix(t.bg, t.surface, 0.5),
        track=mix(t.raised, "#FFFFFF", 0.04),
        border=border,
        shadow="#000000",
        text=_TEXT,
        muted=_MUTED,
        faint=mix(border, _MUTED, 0.35),
        hover=mix(t.surface, light, 0.08),
        primary=light,
        primary_hover=mix(light, "#FFFFFF", 0.18),
        on_primary=t.bg,
        primary_soft=mix(t.surface, light, 0.16),
        green="#34D399",
        amber="#FBBF24",
        purple="#C4A5FB",
        red="#F87C7C",
    )


THEMES: dict[tuple[Background, Highlight], Palette] = {
    (background, highlight): _theme(background, highlight)
    for background in Background
    for highlight in Highlight
}
"""Every theme, by its background and highlight."""


def theme(background: Background, highlight: Highlight) -> Palette:
    """Return the palette for ``background`` lit by ``highlight``."""
    return THEMES[(background, highlight)]


BACKGROUND_SETTING = "theme.background"
"""The stored setting for the background: a :class:`Background` value (stays on the device)."""
HIGHLIGHT_SETTING = "theme.highlight"
"""The stored setting for the highlight: a :class:`Highlight` value (stays on the device)."""


def background_named(value: object) -> Background:
    """Return the background a stored setting names, or the default for anything else."""
    try:
        return Background(value)
    except ValueError:
        return DEFAULT_BACKGROUND


def highlight_named(value: object) -> Highlight:
    """Return the highlight a stored setting names, or the default for anything else."""
    try:
        return Highlight(value)
    except ValueError:
        return DEFAULT_HIGHLIGHT


def choices_of(palette: Palette) -> tuple[Background, Highlight]:
    """Return the background and highlight ``palette`` is made of (the defaults otherwise)."""
    background, _, highlight = palette.name.partition("-")
    return background_named(background), highlight_named(highlight)


DEFAULT_THEME = theme(DEFAULT_BACKGROUND, DEFAULT_HIGHLIGHT)
"""The default theme, Midnight and Gold, also for windows shown before a profile is open."""


def tint(colour: str, palette: Palette) -> str:
    """Return a soft background version of a status colour."""
    return mix(palette.surface, colour, 0.22)


def rarity_colour(rarity: Rarity, palette: Palette) -> str:
    """Return the classic loot colour for a rarity, tuned to stay readable."""
    del palette  # every theme is dark, so one set of colours reads on all of them
    return _RARITY_COLOURS[rarity]


def stat_colour(skill: Skill, palette: Palette) -> str:
    """Return a stat's own colour, for its emblem and its level."""
    del palette  # every theme is dark, so one set of colours reads on all of them
    return _STAT_COLOURS[skill]


_RARITY_COLOURS = {
    Rarity.COMMON: "#CFC4B4",
    Rarity.UNCOMMON: "#3FDD5C",
    Rarity.RARE: "#3D9BFF",
    Rarity.EPIC: "#B866F5",
    Rarity.LEGENDARY: "#FF8C1A",
}

_STAT_COLOURS = {
    Skill.STRENGTH: "#F87171",
    Skill.CONSTITUTION: "#F472B6",
    Skill.INTELLIGENCE: "#60A5FA",
    Skill.DEXTERITY: "#FB923C",
    Skill.WISDOM: "#A78BFA",
    Skill.CHARISMA: "#2DD4BF",
}


def note_colour(colour: NoteColour, palette: Palette) -> str:
    """Return a note's border colour (the paper itself is a neutral highlight), both UIs'."""
    return {
        NoteColour.BLUE: "#60A5FA",
        NoteColour.GREEN: palette.green,
        NoteColour.PINK: "#F472B6",
        NoteColour.PURPLE: palette.purple,
    }[colour]
