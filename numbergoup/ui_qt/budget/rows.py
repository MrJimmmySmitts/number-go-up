"""The rows the Budget panel lists (Qt): a category's line, an entry, a planned category.

Each is a small widget; :class:`RowList` scrolls a column of them. Entries and
planned categories call a menu function on a right-click.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QLayout,
    QProgressBar,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from numbergoup.domain.budget import BudgetLine, Category, Entry, Flow
from numbergoup.domain.money import format_amount
from numbergoup.domain.text import short_date
from numbergoup.ui_qt.style import set_kind

BAR_STEPS = 1000


def line_figures(line: BudgetLine) -> str:
    """Return a line's figures, such as ``120.00 of 400.00 · 280.00 left``."""
    so_far = f"{format_amount(line.actual)} of {format_amount(line.planned)}"
    if not line.in_plan:
        return f"{format_amount(line.actual)} · not in the plan"
    if line.flow is Flow.INCOME:
        more = -line.left
        tail = f"{format_amount(more)} more" if more > 0 else f"{format_amount(line.left)} to come"
    else:
        tail = f"{format_amount(line.left)} left" if line.left >= 0 else (
            f"{format_amount(-line.left)} over"
        )  # fmt: skip
    return f"{so_far} · {tail}"


class LineRow(QWidget):
    """One category in the month: its name, a bar of how much is used, and the figures."""

    def __init__(self, line: BudgetLine) -> None:
        """Show ``line``."""
        super().__init__()
        self.line = line
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(2)
        self.name = QLabel(line.name)
        self.figures = QLabel(line_figures(line))
        self.figures.setObjectName("small")
        self.figures.setWordWrap(True)
        self.bar = QProgressBar()
        self.bar.setObjectName("budget")
        self.bar.setTextVisible(False)
        self.bar.setRange(0, BAR_STEPS)
        self.bar.setValue(round(min(line.share, 1.0) * BAR_STEPS))
        over = line.flow is Flow.SPENDING and line.left < 0
        set_kind(self.bar, flow=line.flow.value, over=over)
        for widget in (self.name, self.bar, self.figures):
            box.addWidget(widget)


class _MenuRow(QLabel):
    """A row of text with a right-click menu."""

    def __init__(self, text: str, menu: Callable[[QPoint], None]) -> None:
        super().__init__(text)
        self.setWordWrap(True)
        self.setToolTip("Right-click to change or delete")
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(lambda point: menu(self.mapToGlobal(point)))


class EntryRow(_MenuRow):
    """One entry of money in or out, with a menu to change or delete it."""

    def __init__(self, entry: Entry, menu: Callable[[QPoint, Entry], None]) -> None:
        """Show ``entry``; a right-click calls ``menu`` with the point and the entry."""
        super().__init__(entry_text(entry), lambda at: menu(at, self.entry))
        self.entry = entry


class CategoryRow(_MenuRow):
    """One planned category, with a menu to change or delete it."""

    def __init__(self, category: Category, menu: Callable[[QPoint, Category], None]) -> None:
        """Show ``category``; a right-click calls ``menu`` with the point and the category."""
        super().__init__(category_text(category), lambda at: menu(at, self.category))
        self.category = category


def entry_text(entry: Entry) -> str:
    """Return how an entry reads, such as ``Sat 5 Dec   -120.50   Groceries · market``."""
    sign = "+" if entry.flow is Flow.INCOME else "−"
    note = f" · {entry.note}" if entry.note else ""
    amount = f"{sign}{format_amount(entry.amount)}"
    return f"{short_date(entry.day)}   {amount}   {entry.category}{note}"


def category_text(category: Category) -> str:
    """Return how a planned category reads, such as ``Groceries · 400.00 a month``."""
    return f"{category.name} · {format_amount(category.amount)} a month"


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
        self._box.setSpacing(6)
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
