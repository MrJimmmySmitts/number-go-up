"""A thin rounded progress bar that can glide to a new value."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QRectF, QSize, QVariantAnimation
from PySide6.QtGui import QColor, QPainter, QPaintEvent
from PySide6.QtWidgets import QSizePolicy, QWidget

from numbergoup.motion import duration
from numbergoup.ui_qt import motion

GLIDE_MS = 500


class GlideBar(QWidget):
    """A rounded bar showing a fraction (0 to 1); :meth:`glide_to` animates changes."""

    def __init__(
        self,
        colour: str,
        track: str,
        *,
        width: int = 150,
        height: int = 6,
        parent: QWidget | None = None,
    ) -> None:
        """Create an empty bar in ``colour`` over ``track``."""
        super().__init__(parent)
        self._colour = QColor(colour)
        self._track = QColor(track)
        self._fraction = 0.0
        self._shown = 0.0
        self._preferred = QSize(width, max(height, 3))
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(self._preferred.height())
        self._animation = QVariantAnimation(self)  # owned by the bar: stops when it's deleted
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._animation.valueChanged.connect(self._show_value)

    @property
    def fraction(self) -> float:
        """Return the value the bar is at (or gliding to)."""
        return self._fraction

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt's name
        """Prefer the width it was made with."""
        return self._preferred

    def set(self, fraction: float) -> None:
        """Jump straight to ``fraction``."""
        self._animation.stop()
        self._fraction = fraction
        self._show_value(fraction)

    def glide_to(self, fraction: float, *, wrapped: bool = False) -> None:
        """Glide to ``fraction``; ``wrapped`` fills to the end first (a level-up).

        With Animations off it jumps there; Reduced makes the glide short.
        """
        self._animation.stop()
        ms = duration(GLIDE_MS * (2 if wrapped else 1), motion.level())
        if ms == 0:
            self.set(fraction)
            return
        start = self._shown
        # A wrap is one run from the current value up past 1.0, shown modulo 1.
        end = fraction + 1.0 if wrapped else fraction
        self._fraction = fraction
        self._animation.setStartValue(start)
        self._animation.setEndValue(end)
        self._animation.setDuration(ms)
        self._animation.start()

    def _show_value(self, value: object) -> None:
        number = float(value)  # type: ignore[arg-type]
        self._shown = number - 1.0 if number > 1.0 else number
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        """Draw the track, then the filled part."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QColor(0, 0, 0, 0))
        height = self.height()
        radius = height / 2
        painter.setBrush(self._track)
        painter.drawRoundedRect(QRectF(0, 0, self.width(), height), radius, radius)
        if self._shown > 0:
            filled = max(height, (self.width()) * min(self._shown, 1.0))
            painter.setBrush(self._colour)
            painter.drawRoundedRect(QRectF(0, 0, filled, height), radius, radius)
