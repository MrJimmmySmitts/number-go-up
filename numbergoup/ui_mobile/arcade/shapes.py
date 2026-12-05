"""Marks made into Flet canvas shapes, reusing last frame's for the marks that didn't change.

Flet sends the phone only what changed since the last update, and it can tell
a shape is unchanged only if it's the same object. So a :class:`ShapeCache`
keeps last frame's shapes by their marks: a frame that changes a few squares
sends a few shapes, and a frame that changes nothing sends nothing at all.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import cast

import flet as ft
import flet.canvas as cv

from numbergoup.ui_mobile.arcade.marks import CIRCLE, LINE, RECT, TEXT, Mark


def _paint(colour: str, stroke: float | None) -> ft.Paint:
    if stroke is None:
        return ft.Paint(color=colour, style=ft.PaintingStyle.FILL, anti_alias=True)
    return ft.Paint(
        color=colour,
        style=ft.PaintingStyle.STROKE,
        stroke_width=stroke,
        stroke_cap=ft.StrokeCap.ROUND,
        anti_alias=True,
    )


def make(mark: Mark) -> cv.Shape:
    """Return a new canvas shape drawing ``mark``.

    Raises:
        ValueError: for a mark of a kind it doesn't know.
    """
    kind, *rest = mark
    if kind == RECT:
        left, top, width, height, radius, colour, stroke = rest
        return cv.Rect(
            _n(left),
            _n(top),
            _n(width),
            _n(height),
            border_radius=ft.BorderRadius.all(_n(radius)),
            paint=_paint(str(colour), _stroke(stroke)),
        )
    if kind == CIRCLE:
        x, y, radius, colour, stroke = rest
        return cv.Circle(_n(x), _n(y), _n(radius), paint=_paint(str(colour), _stroke(stroke)))
    if kind == LINE:
        x1, y1, x2, y2, colour, width = rest
        paint = _paint(str(colour), _n(width))
        return cv.Line(_n(x1), _n(y1), _n(x2), _n(y2), paint=paint)
    if kind == TEXT:
        x, y, words, size, colour, bold = rest
        weight = ft.FontWeight.BOLD if bold else ft.FontWeight.NORMAL
        style = ft.TextStyle(size=_n(size), color=str(colour), weight=weight)
        return cv.Text(_n(x), _n(y), str(words), style=style, alignment=ft.Alignment.CENTER)
    raise ValueError(f"no such mark: {kind!r}")


def _n(value: object) -> float:
    return float(cast("float", value))


def _stroke(value: object) -> float | None:
    return None if value is None else _n(value)


def make_all(marks: Sequence[Mark]) -> list[cv.Shape]:
    """Return new shapes for ``marks`` (for a canvas drawn now and then, not every frame)."""
    return [make(mark) for mark in marks]


class ShapeCache:
    """A canvas's shapes from last frame, by their marks, to reuse."""

    def __init__(self) -> None:
        """Start with nothing drawn."""
        self._marks: list[Mark] = []
        self._shapes: list[cv.Shape] = []

    def shapes(self, marks: Sequence[Mark]) -> list[cv.Shape] | None:
        """Return the shapes for ``marks``, or ``None`` if they're last frame's exactly.

        A mark drawn last frame gets the same shape object again, wherever it is
        in the list; only new marks get new shapes.
        """
        new = list(marks)
        if new == self._marks:
            return None
        spare: dict[Mark, list[cv.Shape]] = {}
        for mark, shape in zip(self._marks, self._shapes, strict=True):
            spare.setdefault(mark, []).append(shape)
        shapes: list[cv.Shape] = []
        for mark in new:
            kept = spare.get(mark)
            shapes.append(kept.pop() if kept else make(mark))
        self._marks, self._shapes = new, shapes
        return shapes
