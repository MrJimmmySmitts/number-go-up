"""The month's growth (Qt): money in and out, what went to goals, and what's free to grow.

Under the goals: the month's figures, the amount free to grow (income less
spending less what went to goals), **Send to goal** to put it towards one, and
**+ Income** and **+ Expense** to put money in or out.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from numbergoup.domain.budget import Flow
from numbergoup.domain.goals import Growth
from numbergoup.domain.money import format_amount
from numbergoup.ui_qt.style import set_kind


def growth_figures(growth: Growth) -> str:
    """Return the month's money on one line, such as ``In 3,200.00 · Out 2,140.00``."""
    parts = [f"In {format_amount(growth.income)}", f"Out {format_amount(growth.spending)}"]
    if growth.set_aside:
        parts.append(f"To goals {format_amount(growth.set_aside)}")
    return " · ".join(parts)


def free_text(growth: Growth) -> str:
    """Return what's free to grow, such as ``1,060.00`` (below nothing when more went out)."""
    return format_amount(growth.free)


class GrowthStrip(QFrame):
    """The month's money, what's free to grow, and buttons to send it on or add more."""

    def __init__(self, send: Callable[[], None], record: Callable[[Flow], None]) -> None:
        """Build the strip: **Send to goal** calls ``send``, the add buttons ``record``."""
        super().__init__()
        self.setObjectName("growthStrip")
        box = QVBoxLayout(self)
        box.setContentsMargins(14, 10, 14, 10)
        box.setSpacing(4)
        self.month = QLabel("")
        self.month.setObjectName("tiny")
        box.addWidget(self.month)
        self.figures = QLabel("")
        self.figures.setObjectName("small")
        self.figures.setWordWrap(True)
        box.addWidget(self.figures)

        row = QHBoxLayout()
        row.setSpacing(6)
        self.caption = QLabel("Free to grow")
        self.caption.setObjectName("small")
        self.free = QLabel("")
        self.free.setObjectName("budgetLeft")
        self.send_button = QPushButton("Send to goal ▾")
        set_kind(self.send_button, kind="primary", size="small")
        self.send_button.setToolTip("Put what's free towards a goal")
        self.send_button.clicked.connect(lambda _checked=False: send())
        self.income_button = QPushButton("+ Income")
        self.expense_button = QPushButton("+ Expense")
        for button, flow in (
            (self.income_button, Flow.INCOME),
            (self.expense_button, Flow.SPENDING),
        ):
            set_kind(button, kind="secondary", size="small")
            button.clicked.connect(lambda _checked=False, f=flow: record(f))
        row.addWidget(self.caption)
        row.addWidget(self.free)
        row.addStretch(1)
        for button in (self.send_button, self.income_button, self.expense_button):
            row.addWidget(button)
        box.addLayout(row)

    def set_compact(self, compact: bool, *, narrow: bool = False) -> None:
        """Leave out the month's figures when small, and use short words when narrow."""
        self.figures.setVisible(not compact)
        self.caption.setText("Free" if narrow else "Free to grow")
        for button, (short, long) in (
            (self.send_button, ("Send ▾", "Send to goal ▾")),
            (self.income_button, ("+ In", "+ Income")),
            (self.expense_button, ("+ Out", "+ Expense")),
        ):
            button.setText(short if narrow else long)

    def show_growth(self, growth: Growth, *, any_goal: bool) -> None:
        """Show ``growth``; **Send to goal** needs something free and a goal to send it to."""
        self.month.setText(f"{growth.first:%B}".upper())
        self.figures.setText(growth_figures(growth))
        self.free.setText(free_text(growth))
        set_kind(self.free, over=growth.free < 0)
        self.send_button.setEnabled(any_goal and growth.free > 0)
