"""A burst of sparks (Qt): a reward moment, only at Full Animations.

Painted points of light fly out from where something was earned, slow and fade. Below
Full nothing bursts (it is movement); the chips and sound still say what happened.
The sparks' paths come from a seeded generator, so a burst looks the same each time.
"""

from __future__ import annotations

import math
import random

from PySide6.QtCore import QEasingCurve, QPoint, QPointF, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QPainter, QPaintEvent
from PySide6.QtWidgets import QWidget

from numbergoup.motion import LONG_MS, moves
from numbergoup.ui_qt import motion

SMALL = 10
"""Sparks for one task or step."""
BIG = 22
"""Sparks for a level-up, a stage or a whole quest."""
REACH = 48
"""How far, in pixels, the sparks travel from where they start (a big burst twice it)."""


class Sparks(QWidget):
    """One burst over ``parent``, gone when it has faded."""

    def __init__(self, parent: QWidget, origin: QPoint, colour: str, count: int) -> None:
        """Start ``count`` sparks of ``colour`` from ``origin`` (in ``parent``'s coordinates)."""
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._colour = QColor(colour)
        reach = REACH * (2 if count >= BIG else 1)
        self._origin = QPointF(reach, reach)
        seed = random.Random(count)  # noqa: S311 - decoration, not security  # nosec B311
        self._paths = [
            (
                2 * math.pi * (i + seed.random() * 0.6) / count,
                reach * (0.55 + 0.45 * seed.random()),
            )
            for i in range(count)
        ]
        self._progress = 0.0
        self.setGeometry(origin.x() - reach, origin.y() - reach, 2 * reach, 2 * reach)
        self._animation = QVariantAnimation(self)  # owned by the burst: stops with it
        self._animation.setStartValue(0.0)
        self._animation.setEndValue(1.0)
        self._animation.setDuration(LONG_MS + LONG_MS // 2)
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._animation.valueChanged.connect(self._step)
        self._animation.finished.connect(self.deleteLater)
        self.show()
        self.raise_()
        self._animation.start()

    @property
    def progress(self) -> float:
        """Return how far the burst has gone (0 to 1)."""
        return self._progress

    def _step(self, value: object) -> None:
        self._progress = float(value)  # type: ignore[arg-type]
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        """Draw each spark along its path, shrinking and fading as it goes."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        light = QColor(self._colour)
        light.setAlphaF(max(0.0, 1 - self._progress**3))  # bright most of the way, then gone
        painter.setBrush(light)
        size = 4.5 * (1 - 0.5 * self._progress)
        for angle, distance in self._paths:
            far = distance * self._progress
            centre = self._origin + QPointF(math.cos(angle) * far, math.sin(angle) * far)
            painter.drawEllipse(centre, size, size)
        painter.end()


def burst(parent: QWidget, origin: QPoint, colour: str, count: int = SMALL) -> Sparks | None:
    """Burst ``count`` sparks of ``colour`` from ``origin``, or nothing below Full Animations."""
    if not moves(motion.level()):
        return None
    return Sparks(parent, origin, colour, count)
