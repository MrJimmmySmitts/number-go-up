"""Where a window sits: on which monitor, where on it, and Mini view's docking.

A :class:`Place` is kept relative to its monitor's work area (the screen less the
taskbar), so it still fits when that monitor moves in the arrangement, and can be
carried to another monitor as it is: the full window and Mini view each open on the
monitor the other was on. A place that no longer fits (the monitor is smaller, or
gone) is pulled back inside (:func:`fit`).

Mini view docks to the left or right edge of its monitor when it's let go near one
(:func:`dock_for`), or floats free anywhere else: no menu, just where it's dragged.

Places are kept in the device's own settings, never synced: each computer has its
own monitors. A stored place is read with care (:meth:`Place.from_text`): anything
damaged reads as none, and the window opens where it would the first time.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from enum import Enum

MAX_COORDINATE = 100_000
"""The furthest a stored place may sit from its monitor's corner, in logical pixels."""
MAX_NAME = 200
"""The longest monitor name kept."""
SNAP_DISTANCE = 32
"""How near an edge (in logical pixels) Mini view must be let go to dock to it."""

Rect = tuple[int, int, int, int]
"""A rectangle: left, top, width and height."""


class Dock(str, Enum):
    """Where Mini view sits: docked to a side of its monitor, or free."""

    FREE = "free"
    LEFT = "left"
    RIGHT = "right"

    @classmethod
    def from_stored(cls, value: object) -> Dock:
        """Return the dock stored as ``value``; an older corner keeps its side.

        Versions before 0.11 kept a corner (``top_right``...): its side is kept.
        Anything else is :attr:`FREE`.
        """
        if not isinstance(value, str):
            return cls.FREE
        if value.endswith("left"):
            return cls.LEFT
        if value.endswith("right"):
            return cls.RIGHT
        return cls.FREE


@dataclass(frozen=True)
class Place:
    """A window's frame relative to its monitor's work area, and whether it's maximised."""

    screen: str
    """The monitor's name, as the display system gives it."""
    x: int
    y: int
    width: int
    height: int
    maximised: bool = False

    @property
    def rect(self) -> Rect:
        """Return the frame, relative to the monitor's work area."""
        return self.x, self.y, self.width, self.height

    def to_text(self) -> str:
        """Return the place as stored in the settings."""
        return json.dumps(
            {"screen": self.screen, "rect": list(self.rect), "maximised": self.maximised},
            separators=(",", ":"),
        )

    @classmethod
    def from_text(cls, text: object) -> Place | None:
        """Return the place stored as ``text``, or ``None`` if it's missing or damaged."""
        if not isinstance(text, str) or not text or len(text) > 2 * MAX_NAME:
            return None
        try:
            data = json.loads(text)
        except ValueError:
            return None
        if not isinstance(data, dict):
            return None
        screen, rect, maximised = data.get("screen"), data.get("rect"), data.get("maximised")
        if not isinstance(screen, str) or len(screen) > MAX_NAME:
            return None
        if not isinstance(maximised, bool):
            return None
        if not isinstance(rect, list) or len(rect) != 4:
            return None
        if not all(isinstance(n, int) and not isinstance(n, bool) for n in rect):
            return None
        x, y, width, height = rect
        if not all(abs(n) <= MAX_COORDINATE for n in rect) or width <= 0 or height <= 0:
            return None
        return cls(screen, x, y, width, height, maximised)


def relative(frame: Rect, area: Rect) -> Rect:
    """Return ``frame`` (on the desktop) relative to the work area ``area``'s corner."""
    return frame[0] - area[0], frame[1] - area[1], frame[2], frame[3]


def fit(rect: Rect, area: Rect, least: tuple[int, int] = (1, 1)) -> Rect:
    """Return ``rect`` (relative to ``area``) placed on the desktop and kept inside ``area``.

    It shrinks to fit, though never below ``least``, then moves in from any edge it's over.
    """
    left, top, width, height = area
    w = min(max(rect[2], least[0]), max(width, least[0]))
    h = min(max(rect[3], least[1]), max(height, least[1]))
    x = min(max(rect[0], 0), max(width - w, 0))
    y = min(max(rect[1], 0), max(height - h, 0))
    return left + x, top + y, w, h


def dock_for(frame: Rect, area: Rect, snap: int = SNAP_DISTANCE) -> Dock:
    """Return where a window let go at ``frame`` docks in the work area ``area``.

    Near the left edge it docks left, near the right edge right; anywhere else it's free.
    """
    left_gap = frame[0] - area[0]
    right_gap = area[0] + area[2] - (frame[0] + frame[2])
    if left_gap <= snap and left_gap <= right_gap:
        return Dock.LEFT
    if right_gap <= snap:
        return Dock.RIGHT
    return Dock.FREE


def docked(frame: Rect, area: Rect, dock: Dock) -> Rect:
    """Return ``frame`` moved flush to ``dock``'s edge of ``area`` (kept inside it).

    Its height and how far down it sits are kept; a free window just stays inside.
    """
    x, y, width, height = fit(relative(frame, area), area)
    if dock is Dock.LEFT:
        x = area[0]
    elif dock is Dock.RIGHT:
        x = area[0] + area[2] - width
    return x, y, width, height
