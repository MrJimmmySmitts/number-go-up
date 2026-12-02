"""A QR code, drawn dark on white (whatever the theme) so phone cameras can read it."""

from __future__ import annotations

import qrcode
from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPaintEvent
from PySide6.QtWidgets import QSizePolicy, QWidget

QUIET_ZONE = 4  # modules of white around the code, as the standard asks
INK = QColor("#111111")
PAPER = QColor("#ffffff")


def qr_matrix(text: str) -> list[list[bool]]:
    """Return the QR code for ``text`` as rows of dark (``True``) and light modules."""
    code = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=0)
    code.add_data(text)
    code.make(fit=True)
    return [[bool(cell) for cell in row] for row in code.get_matrix()]


class QrCode(QWidget):
    """Shows ``text`` as a QR code; empty text shows a blank square."""

    def __init__(self, side: int = 240, parent: QWidget | None = None) -> None:
        """Make a square ``side`` pixels wide."""
        super().__init__(parent)
        self._side = side
        self._text = ""
        self._matrix: list[list[bool]] = []
        self.setFixedSize(QSize(side, side))
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt's name
        """Return the square's size (layouts that align it go by this)."""
        return QSize(self._side, self._side)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt's name
        """Return the square's size: it never shrinks."""
        return self.sizeHint()

    @property
    def text(self) -> str:
        """Return what the code says."""
        return self._text

    def set_text(self, text: str) -> None:
        """Show ``text`` (or nothing, for ``""``)."""
        self._text = text
        self._matrix = qr_matrix(text) if text else []
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        """Draw the white card and the dark modules."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(PAPER)
        painter.drawRoundedRect(QRectF(0, 0, self._side, self._side), 12, 12)
        if not self._matrix:
            painter.end()
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        count = len(self._matrix) + 2 * QUIET_ZONE
        module = max(self._side // count, 1)  # whole pixels keep the edges crisp for cameras
        offset = (self._side - module * count) // 2 + QUIET_ZONE * module
        painter.setBrush(INK)
        for y, row in enumerate(self._matrix):
            for x, dark in enumerate(row):
                if dark:
                    painter.drawRect(offset + x * module, offset + y * module, module, module)
        painter.end()
