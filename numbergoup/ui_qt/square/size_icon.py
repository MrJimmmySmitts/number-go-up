"""A small picture of a panel size: a 4 x 4 grid with the cells it covers filled in."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap

from numbergoup.square.layout import COLUMNS, VISIBLE_ROWS, Size

CELL = 6
GAP = 2
ICON_SIZE = COLUMNS * CELL + (COLUMNS - 1) * GAP  # square: the visible grid is 4 x 4


def size_icon(size: Size, filled: str, empty: str, *, scale: float = 2.0) -> QIcon:
    """Return an icon of ``size``: covered cells in ``filled``, the others in ``empty``."""
    pixels = round(ICON_SIZE * scale)
    pixmap = QPixmap(pixels, pixels)
    pixmap.setDevicePixelRatio(scale)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    for row in range(VISIBLE_ROWS):
        for column in range(COLUMNS):
            covered = column < size.columns and row < size.rows
            painter.setBrush(QColor(filled if covered else empty))
            box = QRectF(column * (CELL + GAP), row * (CELL + GAP), CELL, CELL)
            painter.drawRoundedRect(box, 1.5, 1.5)
    painter.end()
    return QIcon(pixmap)
