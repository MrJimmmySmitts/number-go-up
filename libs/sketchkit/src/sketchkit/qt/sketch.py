"""Qt's sketch: a game drawn with a QPainter, in the game's own units.

:class:`QtSketch` is a :class:`sketchkit.sketch.Sketch` that paints on a widget
(in its ``paintEvent``), placed by a :class:`~sketchkit.fit.Fit` (which the
widget also uses to map clicks back); :data:`MARGIN` is a sensible margin of
pixels round the play area for ``Fit.of``.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen

from sketchkit.fit import Fit
from sketchkit.palette import Palette
from sketchkit.sketch import Point

MARGIN = 12  # pixels round the play area
POINTS_PER_PIXEL = 0.75  # a font's size in points, for text so many pixels tall


class QtSketch:
    """Draws on a painter in the game's units, in the palette's colours."""

    def __init__(self, painter: QPainter, fit: Fit, colours: Palette) -> None:
        """Draw with ``painter``, placed by ``fit``."""
        self.painter = painter
        self.fit = fit
        self.colours = colours
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    def _at(self, x: float, y: float) -> QPointF:
        """Return where the game's point (``x``, ``y``) is on the widget."""
        return QPointF(*self.fit.to_screen(x, y))

    def _rect(self, x: float, y: float, width: float, height: float) -> QRectF:
        corner = self._at(x, y)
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
        self.painter.drawLine(self._at(x, y), self._at(x + width, y + height))
        self.painter.drawLine(self._at(x + width, y), self._at(x, y + height))
        if label:
            self.text(x + width / 2, y + height / 2, label, colour=self.colours.muted)

    def circle(
        self, centre: Point, radius: float, *, line: str | None = None, fill: str | None = None
    ) -> None:
        """Draw a circle."""
        self.painter.setPen(self._pen(line))
        self.painter.setBrush(QColor(fill) if fill else Qt.BrushStyle.NoBrush)
        pixels = radius * self.fit.scale
        self.painter.drawEllipse(self._at(centre.x, centre.y), pixels, pixels)

    def line(self, a: Point, b: Point, *, colour: str | None = None, width: float = 2.0) -> None:
        """Draw a line ``width`` pixels thick, with rounded ends."""
        pen = self._pen(colour or self.colours.text, width)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        self.painter.setPen(pen)
        self.painter.drawLine(self._at(a.x, a.y), self._at(b.x, b.y))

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
        centre = self._at(x, y)
        area = QRectF(centre.x() - 2000, centre.y() - 200, 4000, 400)
        self.painter.drawText(area, Qt.AlignmentFlag.AlignCenter, words)
