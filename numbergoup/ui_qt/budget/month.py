"""The budget's month (Qt): what's left, each category against its plan, and adding money.

Money is put in or out at the bottom: pick a category, type the amount and,
if you like, a note. It goes on today when the month shown is this one, or
else on the month's first day (an entry's menu can move it).
"""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout, QWidget

from numbergoup.design import SPACE_S
from numbergoup.domain.budget import MAX_NOTE_LENGTH, Category, MonthBudget
from numbergoup.ui_qt.budget.rows import LineRow
from numbergoup.ui_qt.widgets.row_list import RowList, faint
from numbergoup.ui_qt.widgets.tip import tip
from numbergoup.wording.budget import NO_PLAN, left_text, totals_text

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import BudgetHost


class MonthView(QWidget):
    """The month: what's left, each category's line, and a row to put money in or out."""

    def __init__(self, host: BudgetHost, parent: QWidget | None = None) -> None:
        """Build the view; :meth:`show_month` fills it."""
        super().__init__(parent)
        self.host = host
        self.day = host.book.today()
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(SPACE_S)
        self.left = QLabel("")
        self.left.setObjectName("budgetLeft")
        self.totals = QLabel("")
        self.totals.setObjectName("small")
        self.totals.setWordWrap(True)
        box.addWidget(self.left)
        box.addWidget(self.totals)
        self.lines = RowList()
        box.addWidget(self.lines, 1)

        adding = QHBoxLayout()
        adding.setSpacing(SPACE_S)
        self.category = QComboBox()
        self.category.setToolTip("The category the money comes in or goes out under")
        self.amount = QLineEdit()
        self.amount.setPlaceholderText("Amount")
        self.amount.setMaxLength(20)
        self.amount.setFixedWidth(84)
        self.note = QLineEdit()
        self.note.setPlaceholderText("Note (if you like)")
        self.note.setMaxLength(MAX_NOTE_LENGTH)
        for field in (self.amount, self.note):
            field.returnPressed.connect(self.add)
        adding.addWidget(self.category, 1)
        adding.addWidget(self.amount)
        adding.addWidget(self.note, 2)
        box.addLayout(adding)

    def set_compact(self, compact: bool) -> None:
        """Keep to what's left and the row for money when small: no totals, lines or note."""
        self.totals.setVisible(not compact)
        self.lines.setVisible(not compact)
        self.note.setVisible(not compact)

    def show_month(self, month: MonthBudget, categories: list[Category], day: date) -> None:
        """Show ``month``; new money goes on ``day`` under one of ``categories``."""
        self.day = day
        self.left.setText(left_text(month))
        self.totals.setText(totals_text(month))
        rows: list[QWidget] = [LineRow(line, self.host.colours) for line in month.lines]
        self.left.setToolTip(
            tip(
                self.host.colours,
                left_text(month),
                "This month's income less its spending.",
                totals_text(month),
            )
        )
        self.lines.show_rows(rows or [faint(NO_PLAN)])
        picked = self.category.currentText()
        self.category.clear()
        for category in categories:
            self.category.addItem(category.name)
        index = self.category.findText(picked)
        if index >= 0:
            self.category.setCurrentIndex(index)
        ready = bool(categories)
        for widget in (self.category, self.amount, self.note):
            widget.setEnabled(ready)

    def add(self) -> None:
        """Put the typed amount in or out; keep what was typed if it can't be."""
        if not self.amount.text().strip() or not self.category.currentText():
            return
        added = self.host.call(
            self.host.book.budget.add_entry,
            self.day,
            self.category.currentText(),
            self.amount.text(),
            self.note.text(),
        )
        if added is not None:
            self.amount.clear()
            self.note.clear()
