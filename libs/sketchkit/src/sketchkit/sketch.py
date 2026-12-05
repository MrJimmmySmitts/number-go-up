"""What a game draws with: a :class:`Sketch`, in the game's own units (no toolkit).

Each UI gives the drawing code a sketch of its own (:mod:`sketchkit.qt` paints a
widget, :mod:`sketchkit.flet` makes canvas shapes), scaled so the game's units
fit the screen (:class:`~sketchkit.fit.Fit`). A sketch draws outlines, flat
fills, circles, lines, text and labelled placeholder boxes in the theme's
colours (:class:`~sketchkit.palette.Palette`).

Points are anything with an ``x`` and a ``y`` (:class:`Point`), such as a game's
own vectors; :class:`XY` is a plain one.
"""

from __future__ import annotations

from typing import NamedTuple, Protocol

from sketchkit.palette import Palette


class Point(Protocol):
    """A point in a game's units: anything with an ``x`` and a ``y``."""

    @property
    def x(self) -> float:
        """Return how far across."""

    @property
    def y(self) -> float:
        """Return how far down (``y`` grows downwards, as on screen)."""


class XY(NamedTuple):
    """A plain point."""

    x: float
    y: float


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
        self, centre: Point, radius: float, *, line: str | None = None, fill: str | None = None
    ) -> None:
        """Draw a circle."""

    def line(self, a: Point, b: Point, *, colour: str | None = None, width: float = 2.0) -> None:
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
