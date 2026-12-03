"""The page dots under a carousel (Qt): one per page, the current one lit; click one to go there.

With many pages the dots give way to a short count, such as ``3 / 14``.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from numbergoup.ui_qt.style import set_kind

MOST_DOTS = 10
DOT_SIZE = 8
HEIGHT = 16


class PageDots(QWidget):
    """A centred row of dots (or a count) for a carousel's pages."""

    chosen = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        """Start with no pages."""
        super().__init__(parent)
        self.setFixedHeight(HEIGHT)  # kept even when empty, so the row never jumps
        self._row = QHBoxLayout(self)
        self._row.setContentsMargins(0, 0, 0, 0)
        self._row.setSpacing(6)
        self._row.addStretch(1)
        self.count = QLabel("")
        self.count.setObjectName("pageCount")
        self._row.addWidget(self.count)
        self._row.addStretch(1)
        self.dots: list[QPushButton] = []

    def show_pages(self, pages: int, current: int) -> None:
        """Show ``pages`` pages with ``current`` lit (nothing for a single page)."""
        use_dots = 1 < pages <= MOST_DOTS
        wanted = pages if use_dots else 0
        while len(self.dots) > wanted:
            dot = self.dots.pop()
            dot.hide()  # gone at once, not only when Qt gets round to deleting it
            self._row.removeWidget(dot)
            dot.deleteLater()
        while len(self.dots) < wanted:
            dot = QPushButton("")
            dot.setObjectName("pageDot")
            dot.setFixedSize(DOT_SIZE, DOT_SIZE)
            dot.setCursor(Qt.CursorShape.PointingHandCursor)
            dot.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            index = len(self.dots)
            dot.clicked.connect(lambda _checked=False, index=index: self.chosen.emit(index))
            self._row.insertWidget(self._row.count() - 2, dot)  # before the count and stretch
            self.dots.append(dot)
        for index, dot in enumerate(self.dots):
            dot.setToolTip(f"Page {index + 1} of {pages}")
            set_kind(dot, current=index == current)
        self.count.setText(f"{current + 1} / {pages}" if pages > MOST_DOTS else "")
        self.count.setVisible(pages > MOST_DOTS)
