"""The design system's tokens: spacing, type, shape, window sizes and colour roles.

Number Go Up follows Material Design 3's rules (``docs/design.md``) in its own colours
and fonts: a 4 px spacing grid, one type scale, a few corner sizes, layouts chosen by
the width they have, and colours by role, with text that meets WCAG AA contrast. Both
UIs take their sizes and colours from here, so the desktop (Qt) and the phone (Flet)
follow one source. No toolkit: sizes are logical pixels, which Flet uses as they are
and Qt reads as ``px`` in a stylesheet.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from sketchkit.palette import Palette, mix

# ----- spacing: a 4 px grid -----

GRID = 4
"""Every margin, gap and padding is a multiple of this."""

SPACE_XS = 4
"""Inside a small control: an icon and its label, a badge's padding."""
SPACE_S = 8
"""Between items in a group: chips in a row, a label and its field."""
SPACE_M = 12
"""Between cards in a grid, and a card's inner padding when it is small."""
SPACE_L = 16
"""A card's or panel's inner padding."""
SPACE_XL = 24
"""Between groups inside a panel, and between panels."""
SPACE_XXL = 32
"""Around a page's content, and before a new section."""

SPACING = (0, SPACE_XS, SPACE_S, SPACE_M, SPACE_L, SPACE_XL, SPACE_XXL, 48, 64)
"""The spacings a layout may use (the grid's steps that are named, and the big ones)."""

# ----- type: Material 3's scale -----


@dataclass(frozen=True)
class TypeRole:
    """One step of the type scale: its size in logical pixels, weight and family."""

    size: int
    weight: int
    serif: bool = False


DISPLAY = TypeRole(36, 400, serif=True)
"""The page's title (The Town Square)."""
HEADLINE = TypeRole(24, 400, serif=True)
"""A window's or a big page's title; the journal's date."""
TITLE_LARGE = TypeRole(22, 500)
"""A number that is the point of the panel (a level, a balance)."""
TITLE_MEDIUM = TypeRole(16, 600)
"""A panel's heading."""
TITLE_SMALL = TypeRole(14, 600)
"""A card's title."""
BODY_LARGE = TypeRole(16, 400)
"""Reading text: notes and the journal."""
BODY_MEDIUM = TypeRole(14, 400)
"""Ordinary text, fields and menus."""
BODY_SMALL = TypeRole(12, 400)
"""Supporting text: a panel's subtitle, a card's blurb."""
LABEL_LARGE = TypeRole(14, 600)
"""Buttons."""
LABEL_MEDIUM = TypeRole(12, 600)
"""Chips, tabs and small buttons."""
LABEL_SMALL = TypeRole(11, 700)
"""Badges and overlines (a rarity, XP on a card): the smallest text there is."""

TYPE_SCALE = (
    DISPLAY,
    HEADLINE,
    TITLE_LARGE,
    TITLE_MEDIUM,
    TITLE_SMALL,
    BODY_LARGE,
    BODY_MEDIUM,
    BODY_SMALL,
    LABEL_LARGE,
    LABEL_MEDIUM,
    LABEL_SMALL,
)
"""Every text size the app uses, largest first."""

SMALLEST_TEXT = LABEL_SMALL.size
"""Nothing is written smaller than this (11 px)."""

# ----- shape: corner sizes -----

CORNER_XS = 4
"""Checkboxes, progress bars."""
CORNER_S = 8
"""Chips, badges, small buttons, menus' items."""
CORNER_M = 12
"""Cards, fields and buttons."""
CORNER_L = 16
"""Panels and dialogs."""
CORNER_XL = 28
"""Sheets on the phone."""
CORNER_FULL = 999
"""Pills and round buttons (half the height, whatever it is)."""

CORNERS = (0, CORNER_XS, CORNER_S, CORNER_M, CORNER_L, CORNER_XL, CORNER_FULL)
"""The corner sizes a shape may use."""

# ----- window sizes -----


class WindowSize(Enum):
    """Material 3's window size classes, chosen by the width there is."""

    COMPACT = "compact"
    """Under 600 px: a phone held upright; one column."""
    MEDIUM = "medium"
    """600 to 839 px: a phone on its side, a narrow window; two columns."""
    EXPANDED = "expanded"
    """840 to 1199 px: a small window; a list beside its detail."""
    LARGE = "large"
    """1200 to 1599 px: a laptop's full screen."""
    EXTRA_LARGE = "extra_large"
    """1600 px and over: a desktop monitor."""


_SIZE_LIMITS = (
    (600, WindowSize.COMPACT),
    (840, WindowSize.MEDIUM),
    (1200, WindowSize.EXPANDED),
    (1600, WindowSize.LARGE),
)


def window_size(width: float) -> WindowSize:
    """Return the size class for a window (or a panel) ``width`` logical pixels wide."""
    for limit, size in _SIZE_LIMITS:
        if width < limit:
            return size
    return WindowSize.EXTRA_LARGE


# ----- colour: roles and contrast -----

AA_TEXT = 4.5
"""WCAG AA's contrast for text."""
AA_LARGE = 3.0
"""WCAG AA's contrast for large text (24 px, or 19 px bold), icons and outlines."""


@dataclass(frozen=True)
class Roles:
    """The colours a screen picks by role, from a theme's :class:`Palette`.

    Material 3's roles in the app's own names: ``bg`` is the background, ``surface``
    a panel, ``raised`` a menu or pop-up, ``field`` an input's well; ``text`` is the
    content on them and ``muted`` the supporting content. ``faint`` and ``border``
    are for outlines, tracks and disabled things only, never for text that has to be
    read. ``accent`` is the brand colour as a fill (with ``on_accent`` on it), and
    ``accent_text`` the brand colour for text, links and icons on a surface;
    ``accent_soft`` is a selected or secondary container, and ``banner`` a panel's
    title band (the surface tinted with the highlight). ``danger_fill`` is a
    destructive button, with ``on_danger`` on it (white: the accent's dark text
    wouldn't read on red).
    """

    bg: str
    surface: str
    raised: str
    field: str
    hover: str
    text: str
    muted: str
    faint: str
    border: str
    accent: str
    on_accent: str
    accent_text: str
    accent_soft: str
    banner: str
    danger: str
    danger_fill: str
    on_danger: str
    success: str
    warning: str
    special: str


_DANGER_FILL = "#B91C1C"  # a deep red that white text reads on


def roles(palette: Palette) -> Roles:
    """Return ``palette``'s colours by role."""
    return Roles(
        bg=palette.bg,
        surface=palette.surface,
        raised=palette.raised,
        field=palette.field,
        hover=palette.hover,
        text=palette.text,
        muted=palette.muted,
        faint=palette.faint,
        border=palette.border,
        accent=palette.primary,
        on_accent=palette.on_primary,
        accent_text=palette.primary,  # every highlight is light enough to read on the dark tones
        accent_soft=palette.primary_soft,
        banner=mix(palette.surface, palette.primary, 0.13),
        danger=palette.red,
        danger_fill=_DANGER_FILL,
        on_danger="#FFFFFF",
        success=palette.green,
        warning=palette.amber,
        special=palette.purple,
    )


def luminance(colour: str) -> float:
    """Return a ``#RRGGBB`` colour's relative luminance (WCAG's formula)."""
    channels = []
    for index in (1, 3, 5):
        value = int(colour[index : index + 2], 16) / 255
        channels.append(value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4)
    red, green, blue = channels
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(first: str, second: str) -> float:
    """Return the contrast ratio between two colours, from 1 to 21 (the design tests' measure)."""
    light, dark = sorted((luminance(first), luminance(second)), reverse=True)
    return (light + 0.05) / (dark + 0.05)
