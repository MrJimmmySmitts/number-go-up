"""The Coffers panel (Qt): savings goals first, and money in and out a click away.

It opens on the goals (:mod:`~numbergoup.ui_qt.budget.goals`): a card for each,
and under them what this month leaves free to grow. **New goal** sets another.
**Money** turns to the money in and out against the monthly plan
(:mod:`~numbergoup.ui_qt.budget.money`), and **Goals** back. Only the view
showing is redrawn.
"""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from PySide6.QtCore import QSize
from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from numbergoup.design import SPACE_M, SPACE_S, SPACE_XL
from numbergoup.ui_qt.budget.goals import GoalsView
from numbergoup.ui_qt.budget.money import MoneyView
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.transitions import changing
from numbergoup.ui_qt.widgets.banner import with_banner

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import BudgetHost


class ShownPageStack(QStackedWidget):
    """Pages on top of each other, as small as the page on show (Qt's asks for the biggest).

    So the Coffers fit a one-row slot with the goals showing, whatever the money view needs.
    """

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt's name
        """Return the page on show's smallest size."""
        page = self.currentWidget()
        return page.minimumSizeHint() if page is not None else super().minimumSizeHint()

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt's name
        """Return the page on show's size."""
        page = self.currentWidget()
        return page.sizeHint() if page is not None else super().sizeHint()


class BudgetPanel(QFrame):
    """The budget: goals to grow towards, and the money in and out behind them."""

    def __init__(self, host: BudgetHost, parent: QWidget | None = None) -> None:
        """Build the panel on the goals."""
        super().__init__(parent)
        self.host = host
        self.setObjectName("card")
        box = QVBoxLayout()
        box.setContentsMargins(SPACE_XL, SPACE_M, SPACE_XL, SPACE_M)
        box.setSpacing(SPACE_S)

        top = with_banner(self, box)
        top.setSpacing(SPACE_S)
        self.heading = QLabel("The Coffers")
        self.heading.setObjectName("heading")
        self.subtitle = QLabel("")
        self.subtitle.setObjectName("small")
        top.addWidget(self.heading)
        top.addWidget(self.subtitle)
        top.addStretch(1)
        self.goals = GoalsView(host)
        self.money = MoneyView(host)
        self.new_goal_button = self._button("New goal", "primary")
        self.new_goal_button.setToolTip(
            "Set a savings goal, with a day to reach it by if you like"
        )
        self.new_goal_button.clicked.connect(lambda _checked=False: self.goals.new_goal())
        self.switch_button = self._button("", "secondary")
        self.switch_button.setToolTip("Switch between your goals and the month's money")
        self.switch_button.clicked.connect(lambda _checked=False: self.toggle())
        top.addWidget(self.new_goal_button)
        top.addWidget(self.switch_button)

        self.stack = ShownPageStack()
        self.stack.addWidget(self.goals)
        self.stack.addWidget(self.money)
        box.addWidget(self.stack, 1)
        self.show_goals()

    @staticmethod
    def _button(text: str, kind: str) -> QPushButton:
        button = QPushButton(text)
        set_kind(button, kind=kind, size="small")
        return button

    def fit_to(self, *, short: bool, narrow: bool) -> None:
        """Leave out the month's figures, totals and notes when small; the heading when narrow."""
        compact = short or narrow
        self.goals.set_compact(compact, narrow=narrow)
        self.money.set_compact(compact)
        self.heading.setVisible(not narrow)
        self.subtitle.setVisible(not compact)

    # ----- moving about -----

    @property
    def showing_money(self) -> bool:
        """Return whether the money in and out is showing (rather than the goals)."""
        return self.stack.currentWidget() is self.money

    def show_goals(self) -> None:
        """Show the goals."""
        with changing(self.stack):
            self.stack.setCurrentWidget(self.goals)
        self.stack.updateGeometry()  # its size follows the page on show
        self.switch_button.setText("Money ›")
        self.subtitle.setText("Goals")
        self.new_goal_button.setVisible(True)
        self.refresh()

    def show_money(self) -> None:
        """Show the money in and out."""
        with changing(self.stack):
            self.stack.setCurrentWidget(self.money)
        self.stack.updateGeometry()  # its size follows the page on show
        self.switch_button.setText("‹ Goals")
        self.subtitle.setText("Money")
        self.new_goal_button.setVisible(False)
        self.refresh()

    def toggle(self) -> None:
        """Turn between the goals and the money."""
        if self.showing_money:
            self.show_goals()
        else:
            self.show_money()

    def follow_today(self, previous: date) -> None:
        """Move on with the day: the money to this month if it showed ``previous``'s."""
        self.money.follow_today(previous)
        self.refresh()

    # ----- drawing -----

    def refresh(self) -> None:
        """Redraw the view showing from the profile."""
        if self.showing_money:
            self.money.refresh()
            return
        goals = self.host.book.goals
        self.goals.show_goals(goals.progress(), goals.growth())
