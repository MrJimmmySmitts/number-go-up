"""Qt's sketch: plain frames and placeholders for drawing a game, in the game's own units.

The games have no art yet, on purpose: a :class:`Sketch` draws outlines, flat
fills, circles, lines and labelled placeholder boxes in the theme's colours.
It's the :class:`numbergoup.drawing.sketch.Sketch` the shared drawing uses. It maps
the game's units onto the widget, keeping their shape and centring the play area, and
maps clicks back (:meth:`Sketch.to_game`).
"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen

from numbergoup.games.arcade.vector import Vec
from numbergoup.palette import Palette

MARGIN = 12  # pixels round the play area
POINTS_PER_PIXEL = 0.75  # a font's size in points, for text so many pixels tall


@dataclass(frozen=True)
class Fit:
    """How the game's units sit on the widget: a scale and an offset, in pixels."""

    scale: float
    left: float
    top: float

    @classmethod
    def of(cls, width: float, height: float, area_width: float, area_height: float) -> Fit:
        """Return the fit of a ``width`` by ``height`` game into an area of pixels."""
        room_x = max(area_width - 2 * MARGIN, 1.0)
        room_y = max(area_height - 2 * MARGIN, 1.0)
        scale = min(room_x / width, room_y / height)
        return cls(scale, (area_width - width * scale) / 2, (area_height - height * scale) / 2)

    def to_screen(self, x: float, y: float) -> QPointF:
        """Return where the game's point (``x``, ``y``) is on the widget."""
        return QPointF(self.left + x * self.scale, self.top + y * self.scale)

    def to_game(self, x: float, y: float) -> Vec:
        """Return the game's point at the widget's pixel (``x``, ``y``)."""
        return Vec((x - self.left) / self.scale, (y - self.top) / self.scale)


class Sketch:
    """Draws on a painter in the game's units, in the palette's colours."""

    def __init__(self, painter: QPainter, fit: Fit, colours: Palette) -> None:
        """Draw with ``painter``, placed by ``fit``."""
        self.painter = painter
        self.fit = fit
        self.colours = colours
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    def _rect(self, x: float, y: float, width: float, height: float) -> QRectF:
        corner = self.fit.to_screen(x, y)
        return QRectF(corner.x(), corner.y(), width * self.fit.scale, height * self.fit.scale)

    def _pen(self, colour: str | None, width: float = 1.5) -> QPen:
        if colour is None:
            return QPen(Qt.PenStyle.NoPen)
        pen = QPen(QColor(colour))
        pen.setWidthF(width)
        return pen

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
        self.painter.setPen(self._pen(line))
        self.painter.setBrush(QColor(fill) if fill else Qt.BrushStyle.NoBrush)
        pixels = radius * self.fit.scale
        self.painter.drawRoundedRect(self._rect(x, y, width, height), pixels, pixels)

    def frame(self, x: float, y: float, width: float, height: float) -> None:
        """Draw the play area's frame."""
        self.box(x, y, width, height, line=self.colours.border, fill=self.colours.surface)

    def placeholder(
        self, x: float, y: float, width: float, height: float, label: str = ""
    ) -> None:
        """Draw a labelled stand-in: an outlined box with a cross through it."""
        self.box(x, y, width, height, line=self.colours.faint)
        self.painter.setPen(self._pen(self.colours.track, 1.0))
        self.painter.drawLine(self.fit.to_screen(x, y), self.fit.to_screen(x + width, y + height))
        self.painter.drawLine(self.fit.to_screen(x + width, y), self.fit.to_screen(x, y + height))
        if label:
            self.text(x + width / 2, y + height / 2, label, colour=self.colours.muted)

    def circle(
        self, centre: Vec, radius: float, *, line: str | None = None, fill: str | None = None
    ) -> None:
        """Draw a circle."""
        self.painter.setPen(self._pen(line))
        self.painter.setBrush(QColor(fill) if fill else Qt.BrushStyle.NoBrush)
        pixels = radius * self.fit.scale
        self.painter.drawEllipse(self.fit.to_screen(centre.x, centre.y), pixels, pixels)

    def line(self, a: Vec, b: Vec, *, colour: str | None = None, width: float = 2.0) -> None:
        """Draw a line ``width`` pixels thick, with rounded ends."""
        pen = self._pen(colour or self.colours.text, width)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        self.painter.setPen(pen)
        self.painter.drawLine(self.fit.to_screen(a.x, a.y), self.fit.to_screen(b.x, b.y))

    def pixels(self, units: float) -> float:
        """Return how many pixels ``units`` of the game take on screen."""
        return units * self.fit.scale

    def points(self, units: float) -> float:
        """Return the font size (points) of text about ``units`` of the game tall."""
        return max(units * self.fit.scale * POINTS_PER_PIXEL, 1.0)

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
        font = QFont(self.painter.font())
        font.setPointSizeF(points)
        font.setBold(bold)
        self.painter.setFont(font)
        self.painter.setPen(QColor(colour or self.colours.text))
        centre = self.fit.to_screen(x, y)
        area = QRectF(centre.x() - 2000, centre.y() - 200, 4000, 400)
        self.painter.drawText(area, Qt.AlignmentFlag.AlignCenter, words)
