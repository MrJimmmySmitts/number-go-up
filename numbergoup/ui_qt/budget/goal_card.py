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

from numbergoup.design import SPACE_M, SPACE_S
from numbergoup.domain.goals import Goal, GoalProgress
from numbergoup.ui_qt.style import set_kind
from numbergoup.wording.budget import goal_figures, share_text

BAR_STEPS = 1000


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
        box = self.box = QVBoxLayout(self)
        box.setContentsMargins(SPACE_M, SPACE_S, SPACE_M, SPACE_S)
        box.setSpacing(4)

        top = QHBoxLayout()
        top.setSpacing(8)
        self.name = QLabel(goal.name)
        self.name.setObjectName("goalName")
        self.share = QLabel(share_text(progress))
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

        self.figures = QLabel(goal_figures(progress, today))
        self.figures.setObjectName("small")
        self.figures.setWordWrap(True)
        box.addWidget(self.figures)

    def set_compact(self, compact: bool) -> None:
        """Leave the figures out when small (they show on hovering instead), and pad less."""
        self.figures.setVisible(not compact)
        margin = 4 if compact else 10
        self.box.setContentsMargins(14, margin, 14, margin)
        hint = "Right-click to change or delete"
        self.setToolTip(f"{self.figures.text()}\n{hint}" if compact else hint)
