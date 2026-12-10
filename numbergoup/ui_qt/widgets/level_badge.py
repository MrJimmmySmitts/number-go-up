"""A round badge showing the character's level."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPaintEvent
from PySide6.QtWidgets import QWidget
from sketchkit.palette import Palette, mix

from numbergoup.design import SMALLEST_TEXT, TITLE_LARGE


class LevelBadge(QWidget):
    """A filled circle with "LV" and the level number, in a soft glow of its colour."""

    def __init__(self, palette: Palette, *, size: int = 54, parent: QWidget | None = None) -> None:
        """Create the badge at level 1."""
        super().__init__(parent)
        self._palette = palette
        self._level = 1
        self.setFixedSize(size, size)

    @property
    def level(self) -> int:
        """Return the level shown."""
        return self._level

    def set(self, level: int) -> None:
        """Show ``level``."""
        self._level = level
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
            light.setAlphaF(0.12 + 0.3 * step / ring)
            painter.setBrush(light)
            painter.drawEllipse(QRectF(step, step, size - 2 * step, size - 2 * step))
        painter.setBrush(QColor(palette.primary))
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
