"""The window for putting money in or out quickly (Qt): a category, an amount, a note.

**+ Income** and **+ Expense** open it. The category can be one already planned
that way, or a new name, which is planned (at nothing a month) as it's used.
The money goes on today.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from arcadeshell.qt.drop_down import DropDown
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from numbergoup.design import SPACE_S, SPACE_XL
from numbergoup.domain.budget import MAX_NAME_LENGTH, MAX_NOTE_LENGTH, Flow
from numbergoup.domain.money import format_amount
from numbergoup.ui_qt.style import set_kind, stylesheet

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import BudgetHost


class MoneyDialog(QDialog):
    """Put money in (``Flow.INCOME``) or out (``Flow.SPENDING``) on today."""

    def __init__(self, host: BudgetHost, flow: Flow) -> None:
        """Build the window for ``flow``, offering the categories planned that way."""
        super().__init__(host.dialog_parent())
        self.host = host
        self.flow = flow
        palette = host.colours
        income = flow is Flow.INCOME
        self.setWindowTitle("Income" if income else "Expense")
        self.setObjectName("page")
        self.setStyleSheet(
            stylesheet(palette) + f" QDialog#page {{ background: {palette.surface}; }}"
        )
        box = QVBoxLayout(self)
        box.setContentsMargins(SPACE_XL, SPACE_XL, SPACE_XL, SPACE_XL)
        box.setSpacing(SPACE_S)
        label = QLabel("MONEY IN" if income else "MONEY OUT")
        label.setObjectName("tiny")
        box.addWidget(label)

        row = QHBoxLayout()
        row.setSpacing(SPACE_S)
        self.category = DropDown()
        self.category.setToolTip("The category it counts against: one planned, or type a new one")
        self.category.setEditable(True)
        self.category.setMinimumWidth(200)
        names = [c.name for c in host.book.budget.categories() if c.flow is flow]
        self.category.addItems(names)
        self.category.setCurrentText("")
        line = self.category.lineEdit()
        if line is not None:
            line.setPlaceholderText("Wages" if income else "Groceries")
            line.setMaxLength(MAX_NAME_LENGTH)
        self.amount = QLineEdit()
        self.amount.setToolTip("How much, such as 12.50")
        self.amount.setPlaceholderText("Amount")
        self.amount.setMaxLength(20)
        self.amount.setFixedWidth(110)
        row.addWidget(self.category, 1)
        row.addWidget(self.amount)
        box.addLayout(row)
        self.note = QLineEdit()
        self.note.setToolTip("A note to remember it by (optional)")
        self.note.setPlaceholderText("Note (if you like)")
        self.note.setMaxLength(MAX_NOTE_LENGTH)
        box.addWidget(self.note)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.setToolTip("Close without adding it")
        set_kind(cancel, kind="secondary")
        cancel.clicked.connect(lambda _checked=False: self.reject())
        self.add_button = QPushButton("Add income" if income else "Add expense")
        self.add_button.setToolTip("Add it to this month")
        set_kind(self.add_button, kind="primary")
        self.add_button.setDefault(True)
        self.add_button.clicked.connect(lambda _checked=False: self.add())
        buttons.addWidget(cancel)
        buttons.addWidget(self.add_button)
        box.addLayout(buttons)
        for field in (self.amount, self.note):
            field.returnPressed.connect(self.add)

    def add(self) -> None:
        """Put the money in or out and close; keep the window open if it can't be."""
        if not self.category.currentText().strip() or not self.amount.text().strip():
            (self.category if not self.category.currentText().strip() else self.amount).setFocus()
            return
        entry = self.host.call(
            self.host.book.budget.record,
            self.host.book.today(),
            self.flow,
            self.category.currentText(),
            self.amount.text(),
            self.note.text(),
        )
        if entry is not None:
            sign = "+" if self.flow is Flow.INCOME else "−"
            self.host.say(f"{sign}{format_amount(entry.amount)} {entry.category}.")
            self.accept()
