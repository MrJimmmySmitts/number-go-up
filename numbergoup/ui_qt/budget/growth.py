"""The month's growth (Qt): money in and out, what went to goals, and what's free to grow.

Under the goals: the month's figures, the amount free to grow (income less
spending less what went to goals), **Send to goal** to put it towards one, and
**+ Income** and **+ Expense** to put money in or out.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtWidgets import (
    QBoxLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)
from sketchkit.palette import Palette

from numbergoup.design import SPACE_M, SPACE_S
from numbergoup.domain.budget import Flow
from numbergoup.domain.goals import Growth
from numbergoup.domain.money import format_amount
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.widgets.tip import card
from numbergoup.wording.budget import growth_figures


def free_text(growth: Growth) -> str:
    """Return what's free to grow, such as ``1,060.00`` (below nothing when more went out)."""
    return format_amount(growth.free)


class GrowthStrip(QFrame):
    """The month's money, what's free to grow, and buttons to send it on or add more."""

    def __init__(
        self, send: Callable[[], None], record: Callable[[Flow], None], palette: Palette
    ) -> None:
        """Build the strip in ``palette``: **Send to goal** calls ``send``, adding ``record``."""
        super().__init__()
        self._palette = palette
        self.setObjectName("growthStrip")
        box = self.box = QVBoxLayout(self)
        box.setContentsMargins(SPACE_M, SPACE_S, SPACE_M, SPACE_S)
        box.setSpacing(4)
        self.month = QLabel("")
        self.month.setObjectName("tiny")
        box.addWidget(self.month)
        self.figures = QLabel("")
        self.figures.setObjectName("small")
        self.figures.setWordWrap(True)
        box.addWidget(self.figures)

        row = QHBoxLayout()
        row.setSpacing(SPACE_S)
        buttons = QHBoxLayout()
        buttons.setSpacing(SPACE_S)
        # The figure and the buttons share a line, or the buttons go under it when narrow.
        self.line = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.line.setSpacing(SPACE_S)
        self.caption = QLabel("Free to grow")
        self.caption.setObjectName("small")
        self.free = QLabel("")
        self.free.setObjectName("budgetLeft")
        self.send_button = QPushButton("Send to goal ▾")
        self.send_button.setToolTip("Put what's free to grow this month towards a goal")
        set_kind(self.send_button, kind="primary", size="small")
        self.send_button.clicked.connect(lambda _checked=False: send())
        self.income_button = QPushButton("+ Income")
        self.income_button.setToolTip("Note money that came in")
        self.expense_button = QPushButton("+ Expense")
        self.expense_button.setToolTip("Note money that went out")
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
            buttons.addWidget(button)
        self.line.addLayout(row, 1)
        self.line.addLayout(buttons)
        box.addLayout(self.line)

    def set_compact(self, compact: bool, *, narrow: bool = False) -> None:
        """Keep to one line when small (no month or figures), and short words when narrow."""
        self.month.setVisible(not compact)
        self.figures.setVisible(not compact)
        margin = 4 if compact else 10
        self.box.setContentsMargins(14, margin, 14, margin)
        self.caption.setText("Free" if narrow else "Free to grow")
        self.line.setDirection(
            QBoxLayout.Direction.TopToBottom if narrow else QBoxLayout.Direction.LeftToRight
        )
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
        explained = card(
            self._palette,
            f"{free_text(growth)} free to grow",
            kind=f"Growth in {growth.first:%B}",
            details=(
                f"In {format_amount(growth.income)}, out {format_amount(growth.spending)},"
                f" to goals {format_amount(growth.set_aside)}",
                "What came in, less what went out and what went to goals",
            ),
            flavour="Coin left idle grows no taller.",
        )
        for label in (self.caption, self.free):
            label.setToolTip(explained)
        self.send_button.setEnabled(any_goal and growth.free > 0)
