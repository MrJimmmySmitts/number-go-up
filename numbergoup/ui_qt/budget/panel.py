"""The Budget panel (Qt): a month of money in and out against the plan.

Arrows in the heading turn the months. A switch picks the view: the month
(what's left, each category's line, and adding money), its entries, or the
plan. Only the view showing is redrawn; the others catch up when picked.
Small, the panel leaves out the month's totals and the notes.
"""

from __future__ import annotations

import functools
from datetime import date
from typing import TYPE_CHECKING

from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from numbergoup.domain.calendar import month_start, shift_month
from numbergoup.ui_qt.budget.entries import EntriesView
from numbergoup.ui_qt.budget.month import MonthView
from numbergoup.ui_qt.budget.plan import PlanView
from numbergoup.ui_qt.style import set_kind

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import BudgetHost

VIEWS = {"month": "Month", "entries": "Entries", "plan": "Plan"}
"""Each view's key, and the name its switch shows."""


class BudgetPanel(QFrame):
    """The budget: a month against the plan, its entries, and the plan."""

    def __init__(self, host: BudgetHost, parent: QWidget | None = None) -> None:
        """Build the panel on this month."""
        super().__init__(parent)
        self.host = host
        self.first = month_start(host.book.today())
        self.view = "month"
        self.setObjectName("card")
        box = QVBoxLayout(self)
        box.setContentsMargins(18, 12, 18, 12)
        box.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(6)
        self.heading = QLabel("Budget")
        self.heading.setObjectName("heading")
        top.addWidget(self.heading)
        top.addStretch(1)
        self.back = self._button("‹", lambda: self.step(-1), "arrow")
        self.title = QLabel("")
        self.title.setObjectName("small")
        self.forward = self._button("›", lambda: self.step(1), "arrow")
        self.this_month = self._button("This month", self.go_this_month, "secondary")
        set_kind(self.this_month, size="small")
        for widget in (self.back, self.title, self.forward, self.this_month):
            top.addWidget(widget)
        box.addLayout(top)

        switch = QHBoxLayout()
        switch.setSpacing(4)
        group = QButtonGroup(self)
        self.switches: dict[str, QPushButton] = {}
        for key, label in VIEWS.items():
            button = QPushButton(label)
            button.setCheckable(True)
            set_kind(button, kind="choice", size="small")
            button.clicked.connect(functools.partial(self._switched, key))
            group.addButton(button)
            switch.addWidget(button)
            self.switches[key] = button
        switch.addStretch(1)
        box.addLayout(switch)

        self.month = MonthView(host)
        self.entries = EntriesView(host)
        self.plan = PlanView(host)
        self._views: dict[str, QWidget] = {
            "month": self.month,
            "entries": self.entries,
            "plan": self.plan,
        }
        self.stack = QStackedWidget()
        for view in self._views.values():
            self.stack.addWidget(view)
        box.addWidget(self.stack, 1)
        self.show_view("month")

    @staticmethod
    def _button(text: str, command: object, kind: str) -> QPushButton:
        button = QPushButton(text)
        set_kind(button, kind=kind)
        button.clicked.connect(lambda _checked=False: command())  # type: ignore[operator]
        return button

    def _switched(self, key: str, _checked: bool = False) -> None:
        self.show_view(key)

    def fit_to(self, *, short: bool, narrow: bool) -> None:
        """Leave out the totals, notes and the This month button when small."""
        compact = short or narrow
        self.month.set_compact(compact)
        self.this_month.setVisible(not compact)
        self.heading.setVisible(not narrow)

    # ----- moving about -----

    def show_view(self, key: str) -> None:
        """Show the view ``key`` (``month``, ``entries`` or ``plan``)."""
        self.view = key
        self.switches[key].setChecked(True)
        self.stack.setCurrentWidget(self._views[key])
        self.refresh()

    def step(self, by: int) -> None:
        """Go ``by`` months on."""
        self.first = shift_month(self.first, by)
        self.refresh()

    def go_this_month(self) -> None:
        """Show this month."""
        self.first = month_start(self.host.book.today())
        self.refresh()

    def follow_today(self, previous: date) -> None:
        """Turn to this month if the panel was showing ``previous``'s (a new day began)."""
        if self.first == month_start(previous):
            self.go_this_month()

    # ----- drawing -----

    def new_money_day(self) -> date:
        """Return the day new money goes on: today in this month, else the month's first."""
        today = self.host.book.today()
        return today if month_start(today) == self.first else self.first

    def refresh(self) -> None:
        """Redraw the view showing from the profile."""
        budget = self.host.book.budget
        self.title.setText(f"{self.first:%B %Y}")
        if self.view == "plan":
            self.plan.show_plan(budget.categories())
            return
        month = budget.month(self.first)
        if self.view == "entries":
            self.entries.show_month(month)
        else:
            self.month.show_month(month, budget.categories(), self.new_money_day())
