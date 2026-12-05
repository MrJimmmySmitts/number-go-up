"""What a game draws with: a :class:`Sketch`, in the game's own units (no toolkit).

Each UI gives the drawing code a sketch of its own (Qt's paints a widget,
Flet's makes canvas shapes), scaled so the game's units fit the screen. The
games have no art yet, on purpose: a sketch draws outlines, flat fills,
circles, lines, text and labelled placeholder boxes in the theme's colours.
"""

from __future__ import annotations

from typing import Protocol

from numbergoup.games.arcade.vector import Vec
from numbergoup.palette import Palette


class Sketch(Protocol):
    """Draws in a game's units, in the palette's colours."""

    colours: Palette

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

    def frame(self, x: float, y: float, width: float, height: float) -> None:
        """Draw the play area's frame."""

    def placeholder(
        self, x: float, y: float, width: float, height: float, label: str = ""
    ) -> None:
        """Draw a labelled stand-in: an outlined box with a cross through it."""

    def circle(
        self, centre: Vec, radius: float, *, line: str | None = None, fill: str | None = None
    ) -> None:
        """Draw a circle."""

    def line(self, a: Vec, b: Vec, *, colour: str | None = None, width: float = 2.0) -> None:
        """Draw a line ``width`` pixels thick, with rounded ends."""

    def pixels(self, units: float) -> float:
        """Return how many pixels ``units`` of the game take on screen."""

    def points(self, units: float) -> float:
        """Return the text size of text about ``units`` of the game tall."""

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


class Turned:
    """A sketch that draws a game turned on its side (across becomes down, for a tall screen).

    Each point's ``x`` and ``y`` swap, so a game ``w`` by ``h`` units is drawn ``h``
    by ``w``. Text stays upright. It suits a game whose layout reads the same either
    way, such as Minesweeper's field.
    """

    def __init__(self, inner: Sketch) -> None:
        """Draw on ``inner``, turned."""
        self.inner = inner
        self.colours = inner.colours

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
        """Draw a rectangle, turned."""
        self.inner.box(y, x, height, width, line=line, fill=fill, radius=radius)

    def frame(self, x: float, y: float, width: float, height: float) -> None:
        """Draw the play area's frame, turned."""
        self.inner.frame(y, x, height, width)

    def placeholder(
        self, x: float, y: float, width: float, height: float, label: str = ""
    ) -> None:
        """Draw a labelled stand-in, turned."""
        self.inner.placeholder(y, x, height, width, label)

    def circle(
        self, centre: Vec, radius: float, *, line: str | None = None, fill: str | None = None
    ) -> None:
        """Draw a circle, turned."""
        self.inner.circle(Vec(centre.y, centre.x), radius, line=line, fill=fill)

    def line(self, a: Vec, b: Vec, *, colour: str | None = None, width: float = 2.0) -> None:
        """Draw a line, turned."""
        self.inner.line(Vec(a.y, a.x), Vec(b.y, b.x), colour=colour, width=width)

    def pixels(self, units: float) -> float:
        """Return how many pixels ``units`` take (the same either way)."""
        return self.inner.pixels(units)

    def points(self, units: float) -> float:
        """Return the text size of text ``units`` tall (the same either way)."""
        return self.inner.points(units)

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
        """Write ``words`` upright, at the turned point."""
        self.inner.text(y, x, words, colour=colour, points=points, bold=bold)
