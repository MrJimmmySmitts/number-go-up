"""A zoomable, movable view of a game bigger than the screen (no toolkit).

Built for a touch screen (pinch to zoom, drag to move). Zoom is measured as
the pixels one unit of the game (one square of a board) takes. It goes from
:attr:`Camera.lowest`, where the whole game fits, to :attr:`Camera.highest`;
below :data:`TAPPABLE` a square is too small to tap safely, so taps wait until
it's zoomed in that far. A game opens zoomed in
just far enough to tap (or as far out as fits, if that's bigger), in the
middle. The view can't be moved further than the game's edge (with a margin),
and a game smaller than the screen sits in the middle.
"""

from __future__ import annotations

from dataclasses import dataclass

from sketchkit.fit import Fit

HIGHEST = 72.0  # pixels a unit, zoomed all the way in
TAPPABLE = 36.0  # pixels a unit before taps are let through
MARGIN = 8.0  # pixels round the game


@dataclass(frozen=True)
class Seen:
    """The part of the game in view, in its units."""

    left: float
    top: float
    width: float
    height: float


class Camera:
    """Where a ``width`` by ``height`` game is shown, and how big."""

    def __init__(self, width: float, height: float) -> None:
        """Look at a game ``width`` by ``height`` units (the screen's size comes later)."""
        self.width = width
        self.height = height
        self.area = (0.0, 0.0)  # the play area, in pixels
        self.scale = 1.0
        self.left = 0.0  # where the game's corner is, in pixels
        self.top = 0.0

    # ----- limits -----

    @property
    def lowest(self) -> float:
        """Return the zoom where the whole game fits."""
        across, down = self.area
        room_x, room_y = max(across - 2 * MARGIN, 1.0), max(down - 2 * MARGIN, 1.0)
        return min(room_x / self.width, room_y / self.height)

    @property
    def highest(self) -> float:
        """Return the most it zooms in (no less than where the game fits)."""
        return max(HIGHEST, self.lowest)

    @property
    def tappable(self) -> bool:
        """Return whether it's zoomed in far enough to tap a square safely."""
        return self.scale >= min(TAPPABLE, self.highest) - 1e-6

    @property
    def whole(self) -> bool:
        """Return whether the whole game is in view."""
        return self.scale <= self.lowest + 1e-6

    # ----- the screen -----

    def fit(self, across: float, down: float) -> Fit:
        """Return where the game is on a play area ``across`` by ``down`` pixels.

        The first time (or when the area changes), it zooms to the opening size
        (in the middle), or keeps the view inside the new area.
        """
        if (across, down) != self.area:
            first = self.area == (0.0, 0.0)
            self.area = (across, down)
            if first:
                self.scale = min(max(self.lowest, TAPPABLE), self.highest)
                self.left = across / 2 - self.width * self.scale / 2
                self.top = down / 2 - self.height * self.scale / 2
            else:
                self.scale = min(max(self.scale, self.lowest), self.highest)
            self._keep_in()
        return Fit(self.scale, self.left, self.top)

    def seen(self) -> Seen:
        """Return the part of the game in view."""
        across, down = self.area
        left, top = -self.left / self.scale, -self.top / self.scale
        right = min(left + across / self.scale, self.width)
        bottom = min(top + down / self.scale, self.height)
        left, top = max(left, 0.0), max(top, 0.0)
        return Seen(left, top, right - left, bottom - top)

    # ----- moving -----

    def pan(self, dx: float, dy: float) -> None:
        """Move the game ``dx``, ``dy`` pixels (a finger dragging it)."""
        self.left += dx
        self.top += dy
        self._keep_in()

    def zoom(self, factor: float, x: float, y: float) -> None:
        """Zoom by ``factor`` round the pixel (``x``, ``y``), which stays put."""
        scale = min(max(self.scale * factor, self.lowest), self.highest)
        at_x, at_y = (x - self.left) / self.scale, (y - self.top) / self.scale
        self.scale = scale
        self.left, self.top = x - at_x * scale, y - at_y * scale
        self._keep_in()

    def _keep_in(self) -> None:
        across, down = self.area
        self.left = _within(self.left, self.width * self.scale, across)
        self.top = _within(self.top, self.height * self.scale, down)


def _within(start: float, size: float, room: float) -> float:
    """Return ``start`` kept so a ``size`` long game stays on ``room`` pixels."""
    if size + 2 * MARGIN <= room:
        return (room - size) / 2  # (it all fits: in the middle)
    return min(max(start, room - size - MARGIN), MARGIN)
