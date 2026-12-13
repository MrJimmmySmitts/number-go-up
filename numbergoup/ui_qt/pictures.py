"""The app's pictures on the desktop (Qt): pixmaps, and the coin drawn in rich text.

Words with coin in them keep the coin sign (:mod:`numbergoup.wording.coin`); a label
showing them puts the coin's picture in its place with :func:`show_coins`, sized to the
label's text, and a tooltip with :func:`with_coins`.
"""

from __future__ import annotations

from html import escape

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QLabel

from numbergoup.pictures import COIN, picture_path, picture_png
from numbergoup.wording.coin import coin_pieces

COIN_HEIGHT = 0.85
"""How high a coin is beside words, as a share of their line."""

_pixmaps: dict[str, QPixmap] = {}  # each loaded once, the first time it's drawn


def picture_pixmap(name: str) -> QPixmap:
    """Return picture ``name`` (see :mod:`numbergoup.pictures`), loaded once."""
    if name not in _pixmaps:
        pixmap = QPixmap()
        pixmap.loadFromData(picture_png(name), "PNG")
        _pixmaps[name] = pixmap
    return _pixmaps[name]


def scaled_picture(name: str, size: int) -> QPixmap:
    """Return picture ``name`` ``size`` px square: crisp if it grows, smoothed if it shrinks."""
    pixmap = picture_pixmap(name)
    smooth = size < pixmap.width()
    mode = (
        Qt.TransformationMode.SmoothTransformation
        if smooth
        else Qt.TransformationMode.FastTransformation
    )
    return pixmap.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio, mode)


def with_coins(text: str, size: int, *, escaped: bool = False) -> str:
    """Return ``text`` as rich text, each coin sign the coin's picture ``size`` pixels high.

    ``text`` is escaped first unless it's ``escaped`` already (rich text itself).
    """
    path = picture_path(COIN).as_posix()
    coin = f'<img src="{path}" width="{size}" height="{size}" align="middle">'
    return "".join(
        coin if piece is None else (piece if escaped else escape(piece))
        for piece in coin_pieces(text)
    )


def coin_size(label: QLabel) -> int:
    """Return how high a coin is drawn in ``label``: most of its line's height."""
    label.ensurePolished()
    return max(round(label.fontMetrics().height() * COIN_HEIGHT), 1)


def show_coins(label: QLabel, text: str) -> None:
    """Show ``text`` in ``label``, the coin's picture in place of each coin sign."""
    label.setTextFormat(Qt.TextFormat.RichText)
    label.setText(with_coins(text, coin_size(label)))
