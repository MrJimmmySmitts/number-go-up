"""The Coffers panel's Goals view (Qt): a card for each goal, then the month's growth.

Each card's **+ Add** asks for an amount to put towards its goal; a card's
right-click changes or deletes it. Below, **Send to goal** offers the goals not
yet reached and asks how much, starting from all that's free to grow.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QInputDialog, QMenu, QMessageBox, QVBoxLayout, QWidget

from numbergoup.domain.budget import Flow
from numbergoup.domain.goals import Goal, GoalProgress, Growth
from numbergoup.domain.money import format_amount
from numbergoup.ui_qt.budget.goal_card import GoalCard
from numbergoup.ui_qt.budget.goal_dialog import GoalDialog
from numbergoup.ui_qt.budget.growth import GrowthStrip
from numbergoup.ui_qt.budget.money_dialog import MoneyDialog
from numbergoup.ui_qt.widgets.row_list import RowList, faint
from numbergoup.wording.budget import NO_GOALS

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import BudgetHost


class GoalsView(QWidget):
    """The goals and how far along each is, then what this month leaves free to grow."""

    def __init__(self, host: BudgetHost, parent: QWidget | None = None) -> None:
        """Build the view; :meth:`show_goals` fills it."""
        super().__init__(parent)
        self.host = host
        self.goals: list[GoalProgress] = []
        self.growth: Growth | None = None
        self.compact = False
        box = self.box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(8)
        self.cards = RowList()
        box.addWidget(self.cards, 1)
        self.strip = GrowthStrip(self.send, self.record, host.colours)
        box.addWidget(self.strip)

    def show_goals(self, goals: list[GoalProgress], growth: Growth) -> None:
        """Show ``goals`` and this month's ``growth``."""
        self.goals, self.growth = goals, growth
        today = self.host.book.today()
        colours = self.host.colours
        cards = [GoalCard(p, today, self.add_to, self.goal_menu, colours) for p in goals]
        for card in cards:
            card.set_compact(self.compact)
        self.cards.show_rows(list[QWidget](cards) or [faint(NO_GOALS)])
        self.strip.show_growth(growth, any_goal=any(not p.reached for p in goals))

    def set_compact(self, compact: bool, *, narrow: bool = False) -> None:
        """Fit a one-row panel: cards without their figures, and the growth on one line."""
        self.compact = compact
        self.box.setSpacing(4 if compact else 8)
        self.strip.set_compact(compact, narrow=narrow)
        for card in self.goal_cards():
            card.set_compact(compact)

    def goal_cards(self) -> list[GoalCard]:
        """Return the cards shown (for tests)."""
        return [row for row in self.cards.rows() if isinstance(row, GoalCard)]

    # ----- putting money towards goals -----

    def add_to(self, goal: Goal, suggested: int = 0) -> None:
        """Ask how much to put towards ``goal`` (starting from ``suggested``), and put it."""
        amount, ok = QInputDialog.getText(
            self.host.dialog_parent(), f"Put towards {goal.name}", "Amount:",
            text=format_amount(suggested) if suggested > 0 else "",
        )  # fmt: skip
        if not ok or not amount.strip():
            return
        put = self.host.call(self.host.book.goals.put_towards, goal.id, amount)
        if put is not None:
            self.host.say(f"Put {format_amount(put.amount)} towards {goal.name}.")

    def send(self) -> None:
        """Offer the goals not yet reached; put what's free towards the one picked."""
        free = self.growth.free if self.growth else 0
        menu = QMenu(self)
        for progress in self.goals:
            if progress.reached:
                continue
            action = QAction(progress.goal.name, menu)
            action.triggered.connect(
                lambda _checked=False, goal=progress.goal: self.add_to(goal, free)
            )
            menu.addAction(action)
        button = self.strip.send_button
        menu.exec(button.mapToGlobal(button.rect().bottomLeft()))

    def record(self, flow: Flow) -> None:
        """Open the window for putting money in or out."""
        MoneyDialog(self.host, flow).exec()

    # ----- changing goals -----

    def new_goal(self) -> None:
        """Open the window for setting a new goal."""
        GoalDialog(self.host).exec()

    def goal_menu(self, point: QPoint, goal: Goal) -> None:
        """Offer changing or deleting ``goal``."""
        menu = QMenu(self)
        for label, command in (
            ("Change…", lambda: GoalDialog(self.host, goal).exec()),
            ("Delete", lambda: self.delete(goal)),
        ):
            action = QAction(label, menu)
            action.triggered.connect(lambda _checked=False, run=command: run())
            menu.addAction(action)
        menu.exec(point)

    def delete(self, goal: Goal) -> None:
        """Delete ``goal`` and what was put towards it, once that's confirmed."""
        answer = QMessageBox.question(
            self.host.dialog_parent(), "Delete the goal",
            f"Delete “{goal.name}”? What was put towards it is free to grow again.",
        )  # fmt: skip
        if answer != QMessageBox.StandardButton.Yes:
            return
        if self.host.call(self.host.book.goals.delete_goal, goal.id) is not None:
            self.host.say(f"Deleted the goal “{goal.name}”.")
