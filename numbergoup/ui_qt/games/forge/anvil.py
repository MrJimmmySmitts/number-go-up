"""The anvil: a marker sweeping back and forth over a glowing band. Click (or Space) to strike."""

from __future__ import annotations

from PySide6.QtCore import QElapsedTimer, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPaintEvent
from PySide6.QtWidgets import QSizePolicy, QWidget

from numbergoup.games.forge import HIT, MISS, SWEET_SHARE, Round, marker_at
from numbergoup.palette import Palette

FRAME_MS = 16
FLASH_MS = 350
HEIGHT = 84
MARKER_WIDTH = 6


class Anvil(QWidget):
    """Draws a :class:`~numbergoup.games.forge.Round`'s band and the moving marker."""

    struck = Signal()

    def __init__(self, palette: Palette, parent: QWidget | None = None) -> None:
        """Start still, with no round."""
        super().__init__(parent)
        self.palette_ = palette
        self.round: Round | None = None
        self._clock = QElapsedTimer()
        self._still = 0.0  # where the marker rests when it isn't moving
        self._flash: int | None = None  # the last strike's score, shown briefly
        self.setFixedHeight(HEIGHT)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._frames = QTimer(self)
        self._frames.setInterval(FRAME_MS)
        self._frames.timeout.connect(self.update)
        self._unflash = QTimer(self)
        self._unflash.setSingleShot(True)
        self._unflash.setInterval(FLASH_MS)
        self._unflash.timeout.connect(self._end_flash)

    @property
    def moving(self) -> bool:
        """Return whether the marker is sweeping."""
        return self._frames.isActive()

    def start(self, round_: Round) -> None:
        """Sweep the marker over ``round_``'s band."""
        self.round = round_
        self._clock.start()
        self._frames.start()
        self.update()

    def stop(self) -> None:
        """Stop the marker where it is."""
        self._still = self.position()
        self._frames.stop()
        self.update()

    def position(self) -> float:
        """Return where the marker is now (0 to 1)."""
        if self.round is None or not self.moving:
            return self._still
        return marker_at(self._clock.elapsed() / 1000, self.round.metal)

    def flash(self, score: int) -> None:
        """Show a strike's score for a moment."""
        self._flash = score
        self._unflash.start()
        self.update()

    def _end_flash(self) -> None:
        self._flash = None
        self.update()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Strike on a click."""
        if event.button() == Qt.MouseButton.LeftButton:
            self.struck.emit()
        super().mousePressEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        """Draw the anvil, the band and the marker."""
        del event
        p = self.palette_
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        track = QRectF(MARKER_WIDTH, 22, self.width() - 2 * MARKER_WIDTH, self.height() - 44)
        painter.setBrush(QColor(p.track))
        painter.drawRoundedRect(track, 10, 10)
        if self.round is not None:
            amber = QColor(p.amber)
            glow = QColor(amber)
            glow.setAlphaF(0.35)
            width = track.width() * self.round.width
            left = track.left() + track.width() * self.round.centre - width / 2
            painter.setBrush(glow)
            painter.drawRoundedRect(QRectF(left, track.top(), width, track.height()), 8, 8)
            sweet = width * SWEET_SHARE
            painter.setBrush(amber)
            painter.drawRoundedRect(
                QRectF(left + (width - sweet) / 2, track.top(), sweet, track.height()), 6, 6
            )
        colour = {None: p.text, MISS: p.red, HIT: p.amber}.get(self._flash, p.green)
        x = track.left() + track.width() * self.position()
        painter.setBrush(QColor(colour))
        painter.drawRoundedRect(
            QRectF(x - MARKER_WIDTH / 2, 6, MARKER_WIDTH, self.height() - 12), 3, 3
        )
        painter.end()
