"""A savings goal's card (Qt): how far along it is, and a button to put money towards it.

The card shows the goal's name, a bar of how much is saved, the figures, and
how much a month keeps it on track when it has a day to be reached by. **+ Add**
puts money towards it; a right-click changes or deletes it.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout

from numbergoup.domain.goals import Goal, GoalProgress
from numbergoup.domain.money import format_amount
from numbergoup.ui_qt.style import set_kind

BAR_STEPS = 1000


def progress_figures(progress: GoalProgress) -> str:
    """Return how far along a goal is, such as ``1,240.00 of 3,000.00``."""
    return f"{format_amount(progress.saved)} of {format_amount(progress.goal.target)}"


def pace_text(progress: GoalProgress, today: date) -> str:
    """Return what's still to do, such as ``1,760.00 to go · 251.43 a month to Jun 2027``."""
    if progress.reached:
        return "Reached!"
    to_go = f"{format_amount(progress.left)} to go"
    monthly = progress.monthly(today)
    due = progress.goal.due
    if monthly is None or due is None:
        return to_go
    if due < today:
        return f"{to_go} · its day has passed"
    return f"{to_go} · {format_amount(monthly)} a month to reach it by {due:%b %Y}"


class GoalCard(QFrame):
    """One goal: its name and share saved, a bar, what's to do, and **+ Add**."""

    def __init__(
        self,
        progress: GoalProgress,
        today: date,
        add: Callable[[Goal], None],
        menu: Callable[[QPoint, Goal], None],
    ) -> None:
        """Show ``progress``; **+ Add** calls ``add`` and a right-click ``menu``."""
        super().__init__()
        self.progress = progress
        goal = progress.goal
        self.setObjectName("goalCard")
        set_kind(self, reached=progress.reached)
        self.setToolTip("Right-click to change or delete")
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(lambda at: menu(self.mapToGlobal(at), goal))
        box = QVBoxLayout(self)
        box.setContentsMargins(14, 10, 14, 10)
        box.setSpacing(4)

        top = QHBoxLayout()
        top.setSpacing(8)
        self.name = QLabel(goal.name)
        self.name.setObjectName("goalName")
        self.share = QLabel(f"{round(progress.share * 100)}%")
        self.share.setObjectName("goalShare")
        self.add_button = QPushButton("+ Add")
        set_kind(self.add_button, kind="secondary", size="small")
        self.add_button.setToolTip(f"Put money towards {goal.name}")
        self.add_button.clicked.connect(lambda _checked=False: add(goal))
        top.addWidget(self.name, 1)
        top.addWidget(self.share)
        top.addWidget(self.add_button)
        box.addLayout(top)

        self.bar = QProgressBar()
        self.bar.setObjectName("goal")
        self.bar.setTextVisible(False)
        self.bar.setRange(0, BAR_STEPS)
        self.bar.setValue(round(progress.share * BAR_STEPS))
        set_kind(self.bar, reached=progress.reached)
        box.addWidget(self.bar)

        self.figures = QLabel(f"{progress_figures(progress)}  ·  {pace_text(progress, today)}")
        self.figures.setObjectName("small")
        self.figures.setWordWrap(True)
        box.addWidget(self.figures)
