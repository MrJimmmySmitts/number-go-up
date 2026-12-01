"""UI theme: palettes, fonts and small Tk helpers."""

from __future__ import annotations

import contextlib
import ctypes
import sys
import tkinter as tk
from collections.abc import Callable
from dataclasses import dataclass
from tkinter import font as tkfont
from typing import Any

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


class Fonts:
    """The fonts Daybook uses, picking the EduPortal faces when installed."""

    def __init__(self, root: tk.Misc) -> None:
        """Create the fonts for ``root``."""
        families = set(tkfont.families(root))

        def pick(*candidates: str) -> str:
            return next((name for name in candidates if name in families), "Helvetica")

        sans = pick("DM Sans", "Segoe UI", "Helvetica Neue", "DejaVu Sans")
        serif = pick("DM Serif Display", "Georgia", "DejaVu Serif")
        symbols = pick("Segoe UI Symbol", sans)
        self.body = tkfont.Font(root=root, family=sans, size=10)
        self.body_bold = tkfont.Font(root=root, family=sans, size=10, weight="bold")
        self.body_struck = tkfont.Font(root=root, family=sans, size=10, overstrike=True)
        self.small = tkfont.Font(root=root, family=sans, size=9)
        self.small_bold = tkfont.Font(root=root, family=sans, size=9, weight="bold")
        self.tiny_bold = tkfont.Font(root=root, family=sans, size=8, weight="bold")
        self.heading = tkfont.Font(root=root, family=sans, size=13, weight="bold")
        self.title = tkfont.Font(root=root, family=serif, size=22)
        self.date = tkfont.Font(root=root, family=serif, size=13)
        self.bullet = tkfont.Font(root=root, family=symbols, size=12)


class Theme:
    """A palette, the fonts, and the screen scale used to size things."""

    def __init__(self, root: tk.Misc, palette: Palette, fonts: Fonts | None = None) -> None:
        """Measure the screen and set up fonts for ``root``."""
        self.palette = palette
        self.fonts = fonts or Fonts(root)
        self.scale = max(root.winfo_fpixels("1i") / 96, 1.0)

    def px(self, value: float) -> int:
        """Convert a size at 100% scaling into pixels on this screen."""
        return round(value * self.scale)


def round_rect(  # noqa: PLR0917 - positional x1, y1, x2, y2 mirrors Tk's canvas API
    canvas: tk.Canvas, x1: float, y1: float, x2: float, y2: float, radius: float, **options: Any
) -> int:
    """Draw a rounded rectangle on ``canvas`` and return its item id."""
    radius = max(0.0, min(radius, (x2 - x1) / 2, (y2 - y1) / 2))
    points = [
        x1 + radius, y1, x2 - radius, y1, x2, y1, x2, y1 + radius,
        x2, y2 - radius, x2, y2, x2 - radius, y2, x1 + radius, y2,
        x1, y2, x1, y2 - radius, x1, y1 + radius, x1, y1,
    ]  # fmt: skip
    return canvas.create_polygon(points, smooth=True, splinesteps=16, **options)


def descendants(widget: tk.Misc) -> list[tk.Widget]:
    """Return every widget inside ``widget``, at any depth."""
    found: list[tk.Widget] = []
    for child in widget.winfo_children():
        if isinstance(child, tk.Toplevel):
            continue
        found.append(child)
        found.extend(descendants(child))
    return found


def with_descendants(widget: tk.Widget) -> list[tk.Widget]:
    """Return ``widget`` followed by everything inside it."""
    return [widget, *descendants(widget)]


def recolour(widget: tk.Widget, old: str, new: str) -> None:
    """Change the background of ``widget`` and its children from ``old`` to ``new``."""
    for item in with_descendants(widget):
        with contextlib.suppress(tk.TclError):
            if str(item.cget("bg")).upper() == old.upper():
                item["bg"] = new


def contains(widget: tk.Misc, x_root: int, y_root: int) -> bool:
    """Return whether the screen point lies inside ``widget``."""
    try:
        left, top = widget.winfo_rootx(), widget.winfo_rooty()
        return left <= x_root < left + widget.winfo_width() and top <= y_root < top + (
            widget.winfo_height()
        )
    except tk.TclError:
        return False


def on_hover(widget: tk.Widget, enter: Callable[[], None], leave: Callable[[], None]) -> None:
    """Call ``enter`` and ``leave`` as the pointer crosses ``widget``'s edge.

    Moving between ``widget``'s own children doesn't count as leaving.
    """

    def handle_leave(event: tk.Event[Any]) -> None:
        if not contains(widget, event.x_root, event.y_root):
            leave()

    for item in with_descendants(widget):
        item.bind("<Enter>", lambda *_args: enter(), add="+")
        item.bind("<Leave>", handle_leave, add="+")


def wrap_to_width(label: tk.Label) -> None:
    """Make ``label`` wrap its text to whatever width it is given."""
    label.bind(
        "<Configure>",
        lambda event: label.configure(wraplength=max(event.width - 4, 40)),
    )


def screen_work_area(window: tk.Misc) -> tuple[int, int, int, int]:
    """Return the usable screen area (left, top, right, bottom), excluding the taskbar."""
    if sys.platform == "win32":

        class Rect(ctypes.Structure):
            _fields_ = [
                ("left", ctypes.c_long),
                ("top", ctypes.c_long),
                ("right", ctypes.c_long),
                ("bottom", ctypes.c_long),
            ]

        rect = Rect()
        get_work_area = 0x0030
        with contextlib.suppress(AttributeError, OSError):
            if ctypes.windll.user32.SystemParametersInfoW(get_work_area, 0, ctypes.byref(rect), 0):
                return rect.left, rect.top, rect.right, rect.bottom
    return 0, 0, window.winfo_screenwidth(), window.winfo_screenheight()
