"""The phone's sketch: a game drawn as marks for a Flet canvas, in the game's own units.

:class:`CanvasSketch` is the :class:`numbergoup.drawing.sketch.Sketch` the
shared drawing uses on the phone. Each frame draws into a fresh one, which
collects plain :mod:`~numbergoup.ui_mobile.arcade.marks` (cheap to make and to
compare); :mod:`~numbergoup.ui_mobile.arcade.shapes` turns them into the
canvas's shapes. Given the part in view, it leaves out whatever is wholly out
of sight (most of a zoomed Minesweeper field), so there's less to send.
"""

from __future__ import annotations

import flet as ft

from numbergoup.drawing.fit import Fit
from numbergoup.games.arcade.vector import Vec
from numbergoup.palette import Palette
from numbergoup.ui_mobile.arcade.marks import CIRCLE, LINE, RECT, TEXT, Mark, px

LINE_WIDTH = 1.5  # an outline's width, in pixels
PIXELS_PER_POINT = 4 / 3  # text sizes are in points, as on the computer
BANNER_ALPHA = 0.92
BANNER_TEXT = 15.0  # the banner's text, in pixels
BANNER_DROP = 2.0  # how far below the top a banner sits, in units, when it has no place


class CanvasSketch:
    """Draws in the game's units, in the palette's colours, as marks."""

    def __init__(
        self, fit: Fit, colours: Palette, view: tuple[float, float, float, float] | None = None
    ) -> None:
        """Draw placed by ``fit``; marks collect in :attr:`marks`.

        With ``view`` (the pixels in sight: left, top, right, bottom), anything
        wholly outside it is left out.
        """
        self.fit = fit
        self.colours = colours
        self.view = view
        self.marks: list[Mark] = []

    def _shows(self, left: float, top: float, right: float, bottom: float) -> bool:
        """Return whether any of the pixels from (left, top) to (right, bottom) are in view."""
        if self.view is None:
            return True
        in_left, in_top, in_right, in_bottom = self.view
        return right >= in_left and bottom >= in_top and left <= in_right and top <= in_bottom

    def box(
        self,
        x: float,
        y: float,
        width: float,
        height: float,
        *,
        line: str | None = None,
        fill: str | None = None,
        radius: float = 0.0,
    ) -> None:
        """Draw a rectangle: an outline in ``line`` and/or filled with ``fill``."""
        left, top = self.fit.to_screen(x, y)
        scale = self.fit.scale
        wide, tall = width * scale, height * scale
        if not self._shows(left, top, left + wide, top + tall):
            return
        place = (px(left), px(top), px(wide), px(tall), px(radius * scale))
        if fill:
            self.marks.append((RECT, *place, fill, None))
        if line:
            self.marks.append((RECT, *place, line, LINE_WIDTH))

    def frame(self, x: float, y: float, width: float, height: float) -> None:
        """Draw the play area's frame."""
        self.box(x, y, width, height, line=self.colours.border, fill=self.colours.surface)

    def placeholder(
        self, x: float, y: float, width: float, height: float, label: str = ""
    ) -> None:
        """Draw a labelled stand-in: an outlined box with a cross through it."""
        self.box(x, y, width, height, line=self.colours.faint)
        track = self.colours.track
        self.line(Vec(x, y), Vec(x + width, y + height), colour=track, width=1.0)
        self.line(Vec(x + width, y), Vec(x, y + height), colour=track, width=1.0)
        if label:
            self.text(x + width / 2, y + height / 2, label, colour=self.colours.muted)

    def circle(
        self, centre: Vec, radius: float, *, line: str | None = None, fill: str | None = None
    ) -> None:
        """Draw a circle."""
        x, y = self.fit.to_screen(centre.x, centre.y)
        size = radius * self.fit.scale
        if not self._shows(x - size, y - size, x + size, y + size):
            return
        place = (px(x), px(y), px(size))
        if fill:
            self.marks.append((CIRCLE, *place, fill, None))
        if line:
            self.marks.append((CIRCLE, *place, line, LINE_WIDTH))

    def line(self, a: Vec, b: Vec, *, colour: str | None = None, width: float = 2.0) -> None:
        """Draw a line ``width`` pixels thick, with rounded ends."""
        x1, y1 = self.fit.to_screen(a.x, a.y)
        x2, y2 = self.fit.to_screen(b.x, b.y)
        if not self._shows(min(x1, x2) - width, min(y1, y2) - width,
                           max(x1, x2) + width, max(y1, y2) + width):  # fmt: skip
            return
        ink = colour or self.colours.text
        self.marks.append((LINE, px(x1), px(y1), px(x2), px(y2), ink, width))

    def pixels(self, units: float) -> float:
        """Return how many pixels ``units`` of the game take on screen."""
        return units * self.fit.scale

    def points(self, units: float) -> float:
        """Return the text size (points) of text about ``units`` of the game tall."""
        return max(units * self.fit.scale / PIXELS_PER_POINT, 1.0)

    def text(
        self,
        x: float,
        y: float,
        words: str,
        *,
        colour: str | None = None,
        points: float = 10.0,
        bold: bool = False,
    ) -> None:
        """Write ``words`` centred on (``x``, ``y``)."""
        left, top = self.fit.to_screen(x, y)
        size = points * PIXELS_PER_POINT
        reach = size * max(len(words), 1)  # (more than the words take, either way)
        if not self._shows(left - reach, top - size, left + reach, top + size):
            return
        ink = colour or self.colours.text
        self.marks.append((TEXT, px(left), px(top), words, px(size), ink, bold))

    def banner(self, words: str, width: float, at: float | None) -> None:
        """Write ``words`` on a band across a game ``width`` units wide, ``at`` units down."""
        colours = self.colours
        tall = (BANNER_TEXT + 22) / self.fit.scale  # in units
        middle = at if at is not None else BANNER_DROP + tall / 2
        backing = ft.Colors.with_opacity(BANNER_ALPHA, colours.raised)
        inset = width * 0.06
        self.box(inset, middle - tall / 2, width - 2 * inset, tall, fill=backing,
                 line=colours.border, radius=tall / 4)  # fmt: skip
        self.text(width / 2, middle, words, points=BANNER_TEXT / PIXELS_PER_POINT, bold=True)
