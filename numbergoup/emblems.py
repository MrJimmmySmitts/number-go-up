"""The stats' emblems: a small drawing for each stat, in any sketch (no toolkit).

Each emblem is drawn with a :class:`~sketchkit.sketch.Sketch`, so the desktop's task
cards (:mod:`sketchkit.qt`) and the phone's (:mod:`sketchkit.flet`) show the same
pictures. An emblem fills a ``size`` square whose top-left corner is (``x``, ``y``),
in the sketch's own units, drawn in one colour:

* Strength: a dumbbell.
* Dexterity: a hammer.
* Constitution: a heart.
* Intelligence: an open book.
* Wisdom: a sparkle.
* Charisma: two people.
"""

from __future__ import annotations

import itertools
from collections.abc import Callable

from sketchkit.sketch import XY, Sketch

from numbergoup.domain.skills import Skill

_Draw = Callable[["_Pen"], None]


class _Pen:
    """Draws in an emblem's own square, from 0 to 1 across and down."""

    def __init__(self, sketch: Sketch, x: float, y: float, size: float, colour: str) -> None:
        self.sketch = sketch
        self.x = x
        self.y = y
        self.size = size
        self.colour = colour

    def at(self, u: float, v: float) -> XY:
        """Return the sketch's point for (``u``, ``v``) in the square."""
        return XY(self.x + u * self.size, self.y + v * self.size)

    def line(self, *points: tuple[float, float], weight: float = 0.07) -> None:
        """Draw lines joining ``points``, ``weight`` of the square thick."""
        width = max(self.sketch.pixels(weight * self.size), 1.0)
        for (u1, v1), (u2, v2) in itertools.pairwise(points):
            self.sketch.line(self.at(u1, v1), self.at(u2, v2), colour=self.colour, width=width)

    def dot(self, u: float, v: float, radius: float) -> None:
        """Draw a filled circle."""
        self.sketch.circle(self.at(u, v), radius * self.size, fill=self.colour)

    def block(self, u: float, v: float, width: float, height: float, round_: float = 0.0) -> None:
        """Draw a filled rectangle, its corners rounded by ``round_`` of the square."""
        self.sketch.box(
            self.x + u * self.size,
            self.y + v * self.size,
            width * self.size,
            height * self.size,
            fill=self.colour,
            radius=round_ * self.size,
        )

    def outline(self, u: float, v: float, width: float, height: float) -> None:
        """Draw a rectangle's outline."""
        self.line((u, v), (u + width, v), (u + width, v + height), (u, v + height), (u, v))


def _strength(pen: _Pen) -> None:
    pen.line((0.22, 0.5), (0.78, 0.5), weight=0.08)
    for left in (0.1, 0.76):
        pen.block(left, 0.3, 0.14, 0.4, 0.04)
    for left in (0.06, 0.9):
        pen.block(left, 0.4, 0.04, 0.2, 0.02)


def _constitution(pen: _Pen) -> None:
    pen.dot(0.34, 0.38, 0.17)
    pen.dot(0.66, 0.38, 0.17)
    steps = 8
    for step in range(steps + 1):
        pen.line((0.2 + 0.6 * step / steps, 0.44), (0.5, 0.82), weight=0.12)


def _intelligence(pen: _Pen) -> None:
    pen.line((0.5, 0.3), (0.12, 0.22), (0.12, 0.72), (0.5, 0.8), (0.88, 0.72), (0.88, 0.22))
    pen.line((0.88, 0.22), (0.5, 0.3), (0.5, 0.8))
    for row in (0.36, 0.48, 0.6):
        pen.line((0.2, row - 0.02), (0.42, row + 0.02), weight=0.035)
        pen.line((0.58, row + 0.02), (0.8, row - 0.02), weight=0.035)


def _dexterity(pen: _Pen) -> None:
    pen.line((0.2, 0.86), (0.64, 0.36), weight=0.09)
    pen.line((0.48, 0.18), (0.86, 0.5), weight=0.17)


def _wisdom(pen: _Pen) -> None:
    pen.line((0.5, 0.1), (0.5, 0.9), weight=0.05)
    pen.line((0.1, 0.5), (0.9, 0.5), weight=0.05)
    pen.line((0.3, 0.3), (0.7, 0.7), weight=0.035)
    pen.line((0.7, 0.3), (0.3, 0.7), weight=0.035)
    pen.dot(0.5, 0.5, 0.13)
    pen.dot(0.84, 0.16, 0.05)
    pen.dot(0.16, 0.84, 0.04)


def _charisma(pen: _Pen) -> None:
    pen.dot(0.34, 0.32, 0.12)
    pen.dot(0.66, 0.32, 0.12)
    pen.block(0.16, 0.5, 0.36, 0.34, 0.12)
    pen.block(0.48, 0.5, 0.36, 0.34, 0.12)


_EMBLEMS: dict[Skill, _Draw] = {
    Skill.STRENGTH: _strength,
    Skill.DEXTERITY: _dexterity,
    Skill.CONSTITUTION: _constitution,
    Skill.INTELLIGENCE: _intelligence,
    Skill.WISDOM: _wisdom,
    Skill.CHARISMA: _charisma,
}


def draw_emblem(
    sketch: Sketch, skill: Skill, *, x: float, y: float, size: float, colour: str
) -> None:
    """Draw ``skill``'s emblem in a ``size`` square at (``x``, ``y``), in ``colour``.

    Args:
        sketch: What to draw with.
        skill: The stat whose emblem to draw.
        x: The square's left edge, in the sketch's units.
        y: The square's top edge.
        size: The square's width and height.
        colour: The colour to draw in.
    """
    _EMBLEMS[skill](_Pen(sketch, x, y, size, colour))


def draw_emblems(
    sketch: Sketch,
    skills: tuple[Skill, ...],
    *,
    width: float,
    height: float,
    colours: Callable[[Skill], str],
) -> None:
    """Draw several stats' emblems side by side, as big as fit, centred in the area.

    Args:
        sketch: What to draw with.
        skills: The stats, in order; none draws nothing.
        width: The area's width, from 0, in the sketch's units.
        height: The area's height, from 0.
        colours: Each stat's colour.
    """
    if not skills or width <= 0 or height <= 0:
        return
    gap = 0.15
    size = min(height, width / (len(skills) + gap * (len(skills) - 1)))
    total = size * (len(skills) + gap * (len(skills) - 1))
    left = (width - total) / 2
    top = (height - size) / 2
    for index, skill in enumerate(skills):
        draw_emblem(
            sketch, skill, x=left + index * size * (1 + gap), y=top, size=size,
            colour=colours(skill),
        )  # fmt: skip
