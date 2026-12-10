"""A glow (Qt): light along the inside edge of a card, brightening on hover, focus and press.

The glow is painted, not a Qt graphics effect (those are slow with many on screen):
a mouse-transparent layer over its card draws thin rounded rings whose light fades
inward from the edge. A card can glow at rest (an Epic or Legendary task); hover and
keyboard focus brighten it and a press brightens it more. The change takes
:data:`~numbergoup.motion.SHORT_MS` at Full and Reduced Animations (light changing is
not movement) and is instant with Animations off.
"""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QEvent, QObject, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QWidget

from numbergoup.motion import SHORT_MS, duration
from numbergoup.ui_qt import motion

DEPTH = 10
"""How far, in pixels, the light reaches in from the edge."""
HOVER = 0.6
"""The glow's strength under the pointer or with keyboard focus (0 to 1)."""
PRESS = 1.0
"""The glow's strength while pressed."""
BRIGHTEST = 0.55
"""The light's opacity at the edge, at full strength."""

_ENTER = frozenset({QEvent.Type.Enter, QEvent.Type.HoverEnter})
_LEAVE = frozenset({QEvent.Type.Leave, QEvent.Type.HoverLeave})


class Glow(QWidget):
    """A card's glow, in ``colour``: faint or none at rest, brighter when touched."""

    def __init__(self, target: QWidget, colour: str, *, corner: int, rest: float = 0.0) -> None:
        """Light ``target``'s inside edge (rounded by ``corner``), at ``rest`` when untouched."""
        super().__init__(target)
        self._target = target
        self._colour = QColor(colour)
        self._corner = corner
        self.rest = rest
        self._strength = rest
        self._hovered = False
        self._focused = False
        self._pressed = False
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._animation = QVariantAnimation(self)  # owned by the glow: stops when it's gone
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._animation.valueChanged.connect(self._show)
        target.installEventFilter(self)
        self.setGeometry(target.rect())
        self.raise_()
        self.show()

    @property
    def strength(self) -> float:
        """Return how bright the glow is now (0 to 1)."""
        return self._strength

    @property
    def aim(self) -> float:
        """Return how bright the glow is heading for, from what's touching the card."""
        if self._pressed:
            return PRESS
        if self._hovered or self._focused:
            return max(self.rest, HOVER)
        return self.rest

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802 - Qt's name
        """Follow the card's size, and brighten or dim as it's touched."""
        kind = event.type()
        if kind == QEvent.Type.Resize:
            self.setGeometry(self._target.rect())
            self.raise_()
            return False
        if kind in _ENTER:
            self._hovered = True
        elif kind in _LEAVE:
            self._hovered = self._pressed = False
        elif kind == QEvent.Type.FocusIn:
            self._focused = True
        elif kind == QEvent.Type.FocusOut:
            self._focused = False
        elif kind == QEvent.Type.MouseButtonPress and _left(event):
            self._pressed = True
        elif kind == QEvent.Type.MouseButtonRelease and _left(event):
            self._pressed = False
        else:
            return super().eventFilter(watched, event)
        self._head_for(self.aim)
        return False

    def _head_for(self, aim: float) -> None:
        self._animation.stop()
        ms = duration(SHORT_MS, motion.level())
        if ms == 0 or aim == self._strength:
            self._show(aim)
            return
        self._animation.setStartValue(self._strength)
        self._animation.setEndValue(aim)
        self._animation.setDuration(ms)
        self._animation.start()

    def _show(self, value: object) -> None:
        self._strength = float(value)  # type: ignore[arg-type]
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        """Draw rings from the edge inward, each fainter than the last."""
        if self._strength <= 0:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        whole = QRectF(self.rect())
        for step in range(DEPTH):
            fade = (1 - step / DEPTH) ** 2
            light = QColor(self._colour)
            light.setAlphaF(min(1.0, BRIGHTEST * self._strength * fade))
            painter.setPen(QPen(light, 1))
            inset = step + 0.5
            corner = max(self._corner - step, 0)
            painter.drawRoundedRect(whole.adjusted(inset, inset, -inset, -inset), corner, corner)
        painter.end()


def _left(event: QEvent) -> bool:
    return isinstance(event, QMouseEvent) and event.button() == Qt.MouseButton.LeftButton
