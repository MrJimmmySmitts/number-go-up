"""A small rounded tag: a coloured label such as the XP or coin a task pays, or a streak."""

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QSizePolicy, QWidget

from numbergoup.design import CORNER_S, LABEL_SMALL


class Pill(QLabel):
    """A label on a rounded, tinted background."""

    def __init__(self, text: str, fg: str, bg: str, *, parent: QWidget | None = None) -> None:
        """Create the tag in ``fg`` on ``bg``."""
        super().__init__(text, parent)
        # Its own size, always: in a tall row it stays a tag, not a block.
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.recolour(fg, bg)

    def recolour(self, fg: str, bg: str, text: str | None = None) -> None:
        """Change the colours (and optionally the text)."""
        if text is not None:
            self.setText(text)
        self.setStyleSheet(
            f"background: {bg}; color: {fg}; border-radius: {CORNER_S}px; padding: 2px 8px;"
            f" font-size: {LABEL_SMALL.size}px; font-weight: {LABEL_SMALL.weight};"
        )
        self.ensurePolished()
        self.setMinimumSize(self.sizeHint())  # a tag never squeezes its text
