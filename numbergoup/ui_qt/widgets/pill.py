"""A small rounded tag: a coloured label such as the XP or coin a task pays, or a streak.

A coin sign in its words is drawn as the coin's picture.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QSizePolicy, QWidget

from numbergoup.design import CORNER_S, LABEL_SMALL
from numbergoup.ui_qt.pictures import show_coins
from numbergoup.wording.coin import COIN


class Pill(QLabel):
    """A label on a rounded, tinted background."""

    def __init__(self, text: str, fg: str, bg: str, *, parent: QWidget | None = None) -> None:
        """Create the tag in ``fg`` on ``bg``."""
        super().__init__(parent)
        self.words = ""
        """What it says, as plain text (a coin as its sign)."""
        # Its own size, always: in a tall row it stays a tag, not a block.
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.recolour(fg, bg, text)

    def recolour(self, fg: str, bg: str, text: str | None = None) -> None:
        """Change the colours (and optionally the text)."""
        self.setStyleSheet(
            f"background: {bg}; color: {fg}; border-radius: {CORNER_S}px; padding: 2px 8px;"
            f" font-size: {LABEL_SMALL.size}px; font-weight: {LABEL_SMALL.weight};"
        )
        self.ensurePolished()
        if text is not None:
            self.words = text
            self.setAccessibleName(text)  # read aloud as words, the coin included
        if text is not None and COIN in text:
            show_coins(self, text)
        elif text is not None:
            self.setTextFormat(Qt.TextFormat.PlainText)
            self.setText(text)
        self.setMinimumSize(self.sizeHint())  # a tag never squeezes its text
