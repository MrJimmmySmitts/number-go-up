"""What the phone's sketch draws, as plain values: marks (no Flet).

A mark is one shape in pixels, as a tuple that starts with its kind, so two
frames' marks can be compared cheaply: the screen hands the canvas new shapes
only for the marks that changed (:mod:`numbergoup.ui_mobile.arcade.shapes`).
Pixels are rounded to a tenth, so a shape that hasn't moved compares equal.
"""

from __future__ import annotations

RECT = "rect"  # (RECT, left, top, width, height, radius, colour, stroke)
CIRCLE = "circle"  # (CIRCLE, x, y, radius, colour, stroke)
LINE = "line"  # (LINE, x1, y1, x2, y2, colour, width)
TEXT = "text"  # (TEXT, x, y, words, size in pixels, colour, bold)

Mark = tuple[str | float | bool | None, ...]


def px(value: float) -> float:
    """Return ``value`` pixels rounded to a tenth (finer than a screen shows)."""
    return round(value, 1)
