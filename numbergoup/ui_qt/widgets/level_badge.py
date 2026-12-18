"""A round badge showing the character's level."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QFont, QPainter, QPaintEvent
from PySide6.QtWidgets import QWidget
from sketchkit.palette import Palette, mix

from numbergoup.design import SMALLEST_TEXT, TITLE_LARGE
from numbergoup.motion import LONG_MS, duration
from numbergoup.ui_qt import motion


class LevelBadge(QWidget):
    """A filled circle with "LV" and the level number, in a soft glow of its colour."""

    def __init__(self, palette: Palette, *, size: int = 54, parent: QWidget | None = None) -> None:
        """Create the badge at level 1."""
        super().__init__(parent)
        self._palette = palette
        self._level = 1
        self._flare = 0.0
        self.setFixedSize(size, size)
        self._animation = QVariantAnimation(self)  # owned by the badge: stops with it
        self._animation.setKeyValueAt(0.0, 0.0)
        self._animation.setKeyValueAt(0.3, 1.0)
        self._animation.setKeyValueAt(1.0, 0.0)
        self._animation.setEasingCurve(QEasingCurve.Type.InOutSine)
        self._animation.valueChanged.connect(self._flared)

    @property
    def level(self) -> int:
        """Return the level shown."""
        return self._level

    @property
    def flare(self) -> float:
        """Return how brightly the level-up flare lights the badge now, 0 to 1 (for tests)."""
        return self._flare

    def set(self, level: int) -> None:
        """Show ``level``."""
        self._level = level
        self.update()

    def flourish(self) -> None:
        """Flare the badge's glow up and back down: a level-up.

        A change of light, so it plays at Full and (short) Reduced Animations, and not
        at all with them off.
        """
        ms = duration(LONG_MS * 2, motion.level())
        if ms == 0:
            return
        self._animation.stop()
        self._animation.setDuration(ms)
        self._animation.start()

    def _flared(self, value: object) -> None:
        self._flare = float(value)  # type: ignore[arg-type]
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        """Draw the glow, the disc and the text."""
        palette = self._palette
        size = self.width()
        ring = max(3, size // 18)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        for step in range(ring):  # the glow: rings fainter towards the outside
            light = QColor(palette.primary)
            light.setAlphaF(min(1.0, 0.12 + 0.3 * step / ring + 0.5 * self._flare))
            painter.setBrush(light)
            painter.drawEllipse(QRectF(step, step, size - 2 * step, size - 2 * step))
        disc = QColor(mix(palette.primary, palette.primary_hover, self._flare))
        painter.setBrush(disc)
        painter.drawEllipse(QRectF(ring, ring, size - 2 * ring, size - 2 * ring))
        small = QFont(self.font())
        small.setPixelSize(SMALLEST_TEXT)
        small.setBold(True)
        painter.setFont(small)
        painter.setPen(QColor(mix(palette.primary, palette.on_primary, 0.75)))
        painter.drawText(
            QRectF(0, size * 0.14, size, size * 0.3), Qt.AlignmentFlag.AlignCenter, "LV"
        )
        big = QFont(self.font())
        big.setPixelSize(TITLE_LARGE.size)
        big.setBold(True)
        painter.setFont(big)
        painter.setPen(QColor(palette.on_primary))
        painter.drawText(
            QRectF(0, size * 0.38, size, size * 0.45),
            Qt.AlignmentFlag.AlignCenter,
            str(self._level),
        )
