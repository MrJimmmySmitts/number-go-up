"""The round completion marker on a task: empty, filling (anticlockwise) or done."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QWidget
from sketchkit.palette import Palette, mix

from numbergoup.palette import tint


class HoldOrb(QWidget):
    """An empty ring, a ring filling as the task is held, or a green tick when done."""

    def __init__(
        self,
        palette: Palette,
        colour: str,
        *,
        done: bool = False,
        size: int = 22,
        parent: QWidget | None = None,
    ) -> None:
        """Create the orb; ``colour`` (the task's rarity) tints the filling ring."""
        super().__init__(parent)
        self._palette = palette
        self._colour = colour
        self.done = done
        self._progress = 0.0
        self._hovering = False
        self.setFixedSize(size, size)

    @property
    def progress(self) -> float:
        """Return how full the ring is (0 to 1)."""
        return self._progress

    def set_hover(self, hovering: bool) -> None:
        """Hint that the task can be held."""
        self._hovering = hovering
        self.update()

    def set_progress(self, progress: float) -> None:
        """Fill the ring to ``progress`` (0 to 1), anticlockwise from the top."""
        self._progress = max(0.0, min(progress, 1.0))
        self.update()

    def set_done(self) -> None:
        """Show the finished tick."""
        self.done = True
        self._progress = 0.0
        self.update()

    def reset(self) -> None:
        """Empty the ring after a cancelled hold."""
        self._progress = 0.0
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        """Draw the ring in its current state."""
        painter = QPainter(self)
        draw_orb(
            painter,
            self.width(),
            self._palette,
            self._colour,
            done=self.done,
            progress=self._progress,
            hovering=self._hovering,
        )


def draw_orb(
    painter: QPainter,
    size: int,
    palette: Palette,
    colour: str,
    *,
    done: bool,
    progress: float = 0.0,
    hovering: bool = False,
) -> None:
    """Draw a completion ring ``size`` across: empty, filling to ``progress``, or done.

    The task cards' orb and the quest steps' ring both draw with this, so they match.
    """
    stroke = max(2.0, size / 9)
    inset = stroke / 2 + 1
    box = QRectF(inset, inset, size - 2 * inset, size - 2 * inset)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    if done:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(palette.green))
        painter.drawEllipse(box.adjusted(-stroke / 2, -stroke / 2, stroke / 2, stroke / 2))
        pen = QPen(QColor("#FFFFFF"), stroke)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.drawPolyline(
            [
                QPointF(size * 0.3, size * 0.52),
                QPointF(size * 0.44, size * 0.66),
                QPointF(size * 0.71, size * 0.36),
            ]
        )
        return
    if progress > 0:
        painter.setPen(QPen(QColor(palette.border), stroke))
        painter.setBrush(QColor(tint(colour, palette)))
        painter.drawEllipse(box)
        pen = QPen(QColor(colour), stroke + 1)
        pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        # Qt angles are in 1/16 degree, counter-clockwise from 3 o'clock.
        painter.drawArc(box, 90 * 16, int(359.9 * progress * 16))
        return
    ring = colour if hovering else mix(palette.faint, colour, 0.35)
    painter.setPen(QPen(QColor(ring), stroke))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawEllipse(box)
