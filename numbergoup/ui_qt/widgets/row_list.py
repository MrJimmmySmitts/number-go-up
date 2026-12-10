"""A scrolling column of rows, replaced all at once, and the quiet line for an empty one.

The Coffers' lists and the Quest Board use it: rows never squeeze, they scroll.
"""

from __future__ import annotations

from PySide6.QtWidgets import QFrame, QLabel, QLayout, QScrollArea, QVBoxLayout, QWidget

from numbergoup.design import SPACE_S


class RowList(QScrollArea):
    """A scrolling column of rows, replaced all at once."""

    def __init__(self, parent: QWidget | None = None) -> None:
        """Make it empty."""
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        holder = QWidget()
        holder.setObjectName("cardPage")
        self._box = QVBoxLayout(holder)
        self._box.setContentsMargins(0, 0, 0, 0)
        self._box.setSpacing(SPACE_S)
        self._box.addStretch(1)
        self._box.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)  # scroll, never squeeze
        self.setWidget(holder)

    def show_rows(self, rows: list[QWidget]) -> None:
        """Show ``rows`` in place of what was there."""
        while self._box.count() > 1:  # all but the stretch at the end
            item = self._box.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.setParent(None)  # gone at once, not at the next event loop
                widget.deleteLater()
        for index, row in enumerate(rows):
            self._box.insertWidget(index, row)

    def rows(self) -> list[QWidget]:
        """Return the rows shown, in order."""
        found = []
        for index in range(self._box.count() - 1):
            item = self._box.itemAt(index)
            widget = item.widget() if item is not None else None
            if widget is not None:
                found.append(widget)
        return found


def faint(text: str) -> QLabel:
    """Return a quiet line of text, for when there's nothing to list."""
    label = QLabel(text)
    label.setObjectName("faint")
    label.setWordWrap(True)
    return label
