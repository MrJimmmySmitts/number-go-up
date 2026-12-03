"""The Observatory's sky: stars to join with clicks, and the faint sketch of what to find.

Click a star to pick it, then another to join them: a line that belongs stays
lit, and one that doesn't fades away. After a join the second star stays
picked, so a figure can be traced in one go. Clicking the picked star (or the
empty sky) lets it go.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QWidget

from numbergoup.games.observatory import Constellation, Line, Point, Tracing, sky_for
from numbergoup.ui_qt.games.observatory.look import (
    GLOW,
    MISSED,
    NIGHT,
    NIGHT_EDGE,
    SKETCH,
    STARLIGHT,
)

SKY_SIZE = (560, 420)
SKETCH_SIZE = (200, 150)
MARGIN = 18  # pixels between the sky's edge and where stars can sit
PICK = 18  # how near a click must be to a star to pick it
STAR_RADIUS = 4.0
FADE_MS = 500


def _paint_night(painter: QPainter, widget: QWidget) -> None:
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor(NIGHT_EDGE), 1))
    painter.setBrush(QColor(NIGHT))
    painter.drawRoundedRect(QRectF(0.5, 0.5, widget.width() - 1, widget.height() - 1), 12, 12)


def _place(widget: QWidget, point: Point, margin: float = MARGIN) -> QPointF:
    """Return where ``point`` (0 to 1 each way) sits in ``widget``, in pixels."""
    return QPointF(
        margin + point[0] * (widget.width() - 2 * margin),
        margin + point[1] * (widget.height() - 2 * margin),
    )


class Sky(QWidget):
    """A patch of sky with a :class:`~numbergoup.games.observatory.Tracing` drawn on it."""

    joined = Signal(int, int)  # the stars to join, by index into :attr:`stars`

    def __init__(self, parent: QWidget | None = None) -> None:
        """Start with an empty sky; :meth:`show_tracing` fills it."""
        super().__init__(parent)
        self.setFixedSize(*SKY_SIZE)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.tracing: Tracing | None = None
        self.stars: tuple[Point, ...] = ()
        self.picked: int | None = None
        self.missed: Line | None = None  # a line that didn't belong, fading
        self._fade = QTimer(self)
        self._fade.setSingleShot(True)
        self._fade.setInterval(FADE_MS)
        self._fade.timeout.connect(self._faded)

    def show_tracing(self, tracing: Tracing | None) -> None:
        """Show ``tracing``'s patch of sky and the lines drawn so far."""
        if tracing is not self.tracing:  # a fresh tracing starts with nothing picked
            self.picked = None
            self.missed = None
        self.tracing = tracing
        self.stars = sky_for(tracing.constellation) if tracing is not None else ()
        self.update()

    def star_at(self, x: float, y: float) -> int | None:
        """Return the star nearest the pixel (``x``, ``y``) if it's near enough to pick."""
        nearest: tuple[float, int] | None = None
        for index, star in enumerate(self.stars):
            spot = _place(self, star)
            distance = ((spot.x() - x) ** 2 + (spot.y() - y) ** 2) ** 0.5
            if distance <= PICK and (nearest is None or distance < nearest[0]):
                nearest = (distance, index)
        return nearest[1] if nearest is not None else None

    def click(self, star: int | None) -> None:
        """Act on a click at ``star`` (``None`` for empty sky): pick it, or join it."""
        if self.tracing is None or self.tracing.done:
            return
        if star is None or star == self.picked:
            self.picked = None
        elif self.picked is None:
            self.picked = star
        else:
            self.joined.emit(self.picked, star)
        self.update()

    def hit(self, star: int) -> None:
        """A join to ``star`` belonged: keep its line lit and pick ``star`` for the next."""
        self.picked = None if self.tracing is not None and self.tracing.done else star
        self.update()

    def miss(self, a: int, b: int) -> None:
        """A join didn't belong: show the line fading, and keep ``a`` picked."""
        self.missed = (a, b)
        self._fade.start()
        self.update()

    def _faded(self) -> None:
        self.missed = None
        self.update()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Pick or join the star under a left click."""
        if event.button() == Qt.MouseButton.LeftButton:
            spot = event.position()
            self.click(self.star_at(spot.x(), spot.y()))
        super().mousePressEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        """Draw the night, the lines drawn so far, a fading miss and the stars."""
        del event
        painter = QPainter(self)
        _paint_night(painter, self)
        if self.tracing is not None:
            pen = QPen(QColor(GLOW), 3 if self.tracing.done else 2)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            for a, b in sorted(self.tracing.drawn):
                painter.drawLine(_place(self, self.stars[a]), _place(self, self.stars[b]))
        if self.missed is not None:
            fading = QColor(MISSED)
            fading.setAlphaF(0.6)
            painter.setPen(QPen(fading, 2, Qt.PenStyle.DashLine))
            a, b = self.missed
            painter.drawLine(_place(self, self.stars[a]), _place(self, self.stars[b]))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(STARLIGHT))
        for star in self.stars:
            painter.drawEllipse(_place(self, star), STAR_RADIUS, STAR_RADIUS)
        if self.picked is not None:
            painter.setPen(QPen(QColor(GLOW), 2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(_place(self, self.stars[self.picked]), 9.0, 9.0)
        painter.end()


class Sketch(QWidget):
    """The faint sketch of a constellation: its shape, to find among the stars."""

    def __init__(self, parent: QWidget | None = None) -> None:
        """Start blank; :meth:`show_constellation` draws one."""
        super().__init__(parent)
        self.setFixedSize(*SKETCH_SIZE)
        self.constellation: Constellation | None = None

    def show_constellation(self, constellation: Constellation | None) -> None:
        """Sketch ``constellation`` (``None`` leaves it blank)."""
        self.constellation = constellation
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        """Draw the shape faintly on the night."""
        del event
        painter = QPainter(self)
        _paint_night(painter, self)
        constellation = self.constellation
        if constellation is not None:
            margin = MARGIN * SKETCH_SIZE[0] / SKY_SIZE[0]
            faint = QColor(SKETCH)
            faint.setAlphaF(0.55)
            painter.setPen(QPen(faint, 1.5))
            stars = [_place(self, star, margin) for star in constellation.stars]
            for a, b in constellation.lines:
                painter.drawLine(stars[a], stars[b])
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(faint)
            for star in stars:
                painter.drawEllipse(star, 2.5, 2.5)
        painter.end()
