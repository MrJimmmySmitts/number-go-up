"""The budget's plan (Qt): income and spending categories, each with its amount a month.

A category is added at the bottom (a name, income or spending, and an amount)
and renamed, re-planned, switched between income and spending or deleted from
its right-click menu. Deleting one keeps its entries, as unplanned.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from arcadeshell.qt.drop_down import DropDown
from PySide6.QtCore import QPoint
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMenu,
    QVBoxLayout,
    QWidget,
)

from numbergoup.design import SPACE_S
from numbergoup.domain.budget import MAX_NAME_LENGTH, Category, Flow
from numbergoup.domain.money import format_amount
from numbergoup.ui_qt.budget.rows import CategoryRow
from numbergoup.ui_qt.widgets.row_list import RowList, faint

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import BudgetHost

NO_CATEGORIES = "Add what comes in each month (wages) and what goes out (rent, groceries)."


def _heading(text: str) -> QLabel:
    label = QLabel(text.upper())
    label.setObjectName("small")
    return label


class PlanView(QWidget):
    """The plan's categories, income then spending, and a row to add one."""

    def __init__(self, host: BudgetHost, parent: QWidget | None = None) -> None:
        """Build the view; :meth:`show_plan` fills it."""
        super().__init__(parent)
        self.host = host
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(SPACE_S)
        self.list = RowList()
        box.addWidget(self.list, 1)

        adding = QHBoxLayout()
        adding.setSpacing(SPACE_S)
        self.name = QLineEdit()
        self.name.setPlaceholderText("Add a category…")
        self.name.setMaxLength(MAX_NAME_LENGTH)
        self.flow = DropDown()
        for flow in (Flow.SPENDING, Flow.INCOME):
            self.flow.addItem(flow.label, flow)
        self.amount = QLineEdit()
        self.amount.setPlaceholderText("A month")
        self.amount.setMaxLength(20)
        self.amount.setFixedWidth(84)
        for field in (self.name, self.amount):
            field.returnPressed.connect(self.add)
        adding.addWidget(self.name, 1)
        adding.addWidget(self.flow)
        adding.addWidget(self.amount)
        box.addLayout(adding)

    def show_plan(self, categories: list[Category]) -> None:
        """List ``categories`` under Income and Spending."""
        rows: list[QWidget] = []
        for flow in Flow:
            planned = [c for c in categories if c.flow is flow]
            if planned:
                total = format_amount(sum(c.amount for c in planned))
                rows.append(_heading(f"{flow.label} · {total} a month"))
                rows += [
                    CategoryRow(category, self.host.colours, self.category_menu)
                    for category in planned
                ]
        self.list.show_rows(rows or [faint(NO_CATEGORIES)])

    def category_rows(self) -> list[CategoryRow]:
        """Return the categories' rows, in order (for tests and tools)."""
        return [row for row in self.list.rows() if isinstance(row, CategoryRow)]

    def add(self) -> None:
        """Add the typed category; keep what was typed if it can't be added."""
        if not self.name.text().strip():
            return
        flow = self.flow.currentData()
        added = self.host.call(
            self.host.book.budget.add_category, self.name.text(), flow, self.amount.text()
        )
        if added is not None:
            self.name.clear()
            self.amount.clear()

    # ----- changing a category -----

    def category_menu(self, point: QPoint, category: Category) -> None:
        """Offer renaming, re-planning, switching or deleting ``category``."""
        other = Flow.INCOME if category.flow is Flow.SPENDING else Flow.SPENDING
        menu = QMenu(self)
        for label, command in (
            ("Rename…", lambda: self.rename(category)),
            ("Change the amount…", lambda: self.replan(category)),
            (f"Make it {other.label.lower()}", lambda: self.change(category, flow=other)),
            ("Delete", lambda: self.delete(category)),
        ):
            action = QAction(label, menu)
            action.triggered.connect(lambda _checked=False, run=command: run())
            menu.addAction(action)
        menu.exec(point)

    def change(
        self,
        category: Category,
        *,
        name: str | None = None,
        flow: Flow | None = None,
        amount: str | None = None,
    ) -> None:
        """Save ``category`` with whichever of its parts are given changed."""
        self.host.call(
            self.host.book.budget.change_category,
            category.id,
            category.name if name is None else name,
            category.flow if flow is None else flow,
            format_amount(category.amount) if amount is None else amount,
        )

    def rename(self, category: Category) -> None:
        """Ask for a new name."""
        name, ok = QInputDialog.getText(
            self.host.dialog_parent(), "Rename category", "Name:", text=category.name
        )
        if ok:
            self.change(category, name=name)

    def replan(self, category: Category) -> None:
        """Ask for a new amount a month."""
        amount, ok = QInputDialog.getText(
            self.host.dialog_parent(), "Change the amount", "Amount a month:",
            text=format_amount(category.amount),
        )  # fmt: skip
        if ok:
            self.change(category, amount=amount)

    def delete(self, category: Category) -> None:
        """Take ``category`` out of the plan (its entries stay)."""
        if self.host.call(self.host.book.budget.delete_category, category.id) is not None:
            self.host.say(f"Took “{category.name}” out of the plan; its entries stay.")
