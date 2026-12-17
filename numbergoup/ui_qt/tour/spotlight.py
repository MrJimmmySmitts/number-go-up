"""The spotlight: the window dimmed, but for a rounded hole around one part of it.

It lies over the whole window and takes every click and key, so nothing under it
is used while the tour is on. The hole glides from one stop to the next at Full
Animations (it's movement), and jumps there at Reduced and Off.
"""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPoint, QRect, QRectF, QSize, Qt, QVariantAnimation
from PySide6.QtGui import (
    QColor,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
    QWheelEvent,
)
from PySide6.QtWidgets import QWidget

from numbergoup.design import CORNER_L, SPACE_S, roles
from numbergoup.motion import MEDIUM_MS, duration, moves
from numbergoup.palette import Palette
from numbergoup.ui_qt import motion

DIM = 0.72
"""How much of the background colour covers the window outside the hole (0 to 1)."""
PADDING = SPACE_S
"""How far, in pixels, the hole reaches past the part it lights."""
RING = 2
"""The width, in pixels, of the highlight's ring around the hole."""


def card_place(hole: QRect, card: QSize, area: QRect, gap: int) -> QPoint:
    """Return where a ``card``-sized card goes beside ``hole``, inside ``area``.

    Below the hole if it fits, else above, else to the right, else to the left; a
    hole too big for any of those (a wide panel) has the card inside it, at its foot.
    The card is centred on the hole along the side it's on, and never leaves ``area``.
    """
    inner = area.adjusted(gap, gap, -gap, -gap)
    x = hole.x() + (hole.width() - card.width()) // 2
    y = hole.y() + (hole.height() - card.height()) // 2
    if hole.bottom() + gap + card.height() <= inner.bottom():
        y = hole.bottom() + gap
    elif hole.top() - gap - card.height() >= inner.top():
        y = hole.top() - gap - card.height()
    elif hole.right() + gap + card.width() <= inner.right():
        x = hole.right() + gap
    elif hole.left() - gap - card.width() >= inner.left():
        x = hole.left() - gap - card.width()
    else:
        y = hole.bottom() - gap - card.height()
    x = max(inner.left(), min(x, inner.right() - card.width()))
    y = max(inner.top(), min(y, inner.bottom() - card.height()))
    return QPoint(x, y)


class Spotlight(QWidget):
    """The dimmed window with its hole; it takes every click so nothing under it is used."""

    def __init__(self, window: QWidget, palette: Palette) -> None:
        """Cover ``window``, dimmed in ``palette``'s background, with no hole yet."""
        super().__init__(window)
        colours = roles(palette)
        self._dim = QColor(colours.bg)
        self._dim.setAlphaF(DIM)
        self._ring = QColor(colours.accent)
        self._hole = QRectF()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._glide = QVariantAnimation(self)  # owned by the spotlight: gone with it
        self._glide.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._glide.valueChanged.connect(self._move_hole)
        self.setGeometry(window.rect())

    @property
    def hole(self) -> QRect:
        """Return where the hole is now (where it's gliding to, once it's there)."""
        return self._hole.toAlignedRect()

    def light(self, part: QRect, *, glide: bool) -> QRect:
        """Open the hole around ``part`` (in this widget's coordinates); return where it ends.

        With ``glide``, and at Full Animations, it travels there from where it was.
        """
        end = QRectF(part.adjusted(-PADDING, -PADDING, PADDING, PADDING))
        self._glide.stop()
        level = motion.level()
        if glide and moves(level) and not self._hole.isEmpty():
            self._glide.setDuration(duration(MEDIUM_MS, level))
            self._glide.setStartValue(QRectF(self._hole))
            self._glide.setEndValue(end)
            self._glide.start()
        else:
            self._move_hole(end)
        return end.toAlignedRect()

    def _move_hole(self, value: object) -> None:
        if isinstance(value, QRectF):
            self._hole = value
            self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        """Dim all but the hole, and ring the hole in the highlight."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        outside = QPainterPath()
        outside.addRect(QRectF(self.rect()))
        if not self._hole.isEmpty():
            hole = QPainterPath()
            hole.addRoundedRect(self._hole, CORNER_L, CORNER_L)
            outside = outside.subtracted(hole)
        painter.fillPath(outside, self._dim)
        if not self._hole.isEmpty():
            painter.setPen(QPen(self._ring, RING))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(self._hole, CORNER_L, CORNER_L)
        painter.end()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Take the click, so nothing under the spotlight is pressed."""
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Take the release too."""
        event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Take the double-click too."""
        event.accept()

    def wheelEvent(self, event: QWheelEvent) -> None:  # noqa: N802 - Qt's name
        """Take the wheel, so the Town Square doesn't scroll away from the stop."""
        event.accept()
