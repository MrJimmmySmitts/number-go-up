"""The phone's sketch: a game drawn as Flet canvas shapes, in the game's own units.

:class:`CanvasSketch` is the :class:`numbergoup.drawing.sketch.Sketch` the
shared drawing uses on the phone. Each frame draws into a fresh one, and the
screen hands its :attr:`~CanvasSketch.shapes` to the canvas.
"""

from __future__ import annotations

import flet as ft
import flet.canvas as cv

from numbergoup.drawing.fit import Fit
from numbergoup.games.arcade.vector import Vec
from numbergoup.palette import Palette

LINE = 1.5  # an outline's width, in pixels
PIXELS_PER_POINT = 4 / 3  # text sizes are in points, as on the computer
BANNER_ALPHA = 0.92
BANNER_TEXT = 15.0  # the banner's text, in pixels
BANNER_DROP = 2.0  # how far below the top a banner sits, in units, when it has no place


class CanvasSketch:
    """Draws in the game's units, in the palette's colours, as canvas shapes."""

    def __init__(self, fit: Fit, colours: Palette) -> None:
        """Draw placed by ``fit``; the shapes collect in :attr:`shapes`."""
        self.fit = fit
        self.colours = colours
        self.shapes: list[cv.Shape] = []

    @staticmethod
    def _paint(colour: str, *, stroke: float | None = None) -> ft.Paint:
        if stroke is None:
            return ft.Paint(color=colour, style=ft.PaintingStyle.FILL, anti_alias=True)
        return ft.Paint(
            color=colour,
            style=ft.PaintingStyle.STROKE,
            stroke_width=stroke,
            stroke_cap=ft.StrokeCap.ROUND,
            anti_alias=True,
        )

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
        corner = ft.BorderRadius.all(radius * scale)
        for colour, stroke in ((fill, None), (line, LINE)):
            if colour:
                self.shapes.append(
                    cv.Rect(
                        left,
                        top,
                        width * scale,
                        height * scale,
                        border_radius=corner,
                        paint=self._paint(colour, stroke=stroke),
                    )
                )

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
        for colour, stroke in ((fill, None), (line, LINE)):
            if colour:
                paint = self._paint(colour, stroke=stroke)
                self.shapes.append(cv.Circle(x, y, radius * self.fit.scale, paint=paint))

    def line(self, a: Vec, b: Vec, *, colour: str | None = None, width: float = 2.0) -> None:
        """Draw a line ``width`` pixels thick, with rounded ends."""
        x1, y1 = self.fit.to_screen(a.x, a.y)
        x2, y2 = self.fit.to_screen(b.x, b.y)
        paint = self._paint(colour or self.colours.text, stroke=width)
        self.shapes.append(cv.Line(x1, y1, x2, y2, paint=paint))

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
        style = ft.TextStyle(
            size=points * PIXELS_PER_POINT,
            color=colour or self.colours.text,
            weight=ft.FontWeight.BOLD if bold else ft.FontWeight.NORMAL,
        )
        self.shapes.append(cv.Text(left, top, words, style=style, alignment=ft.Alignment.CENTER))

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
