"""The window for setting or changing a savings goal (Qt): a name, a target, perhaps a day.

The service checks what's typed: a refusal is said, and the window stays open
with what was typed.
"""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout

from numbergoup.design import SPACE_S, SPACE_XL
from numbergoup.domain.budget import MAX_NAME_LENGTH
from numbergoup.domain.goals import Goal
from numbergoup.domain.money import format_amount
from numbergoup.ui_qt.style import set_kind, stylesheet
from numbergoup.ui_qt.widgets.date_picker import DatePicker

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import BudgetHost

NO_DAY = "No day to reach it by"


class GoalDialog(QDialog):
    """Set a new goal, or change ``goal``: its name, its target, and a day to reach it by."""

    def __init__(self, host: BudgetHost, goal: Goal | None = None) -> None:
        """Build the window, filled in from ``goal`` when changing one."""
        super().__init__(host.dialog_parent())
        self.host = host
        self.goal = goal
        self.due = goal.due if goal else None
        palette = host.colours
        self.setWindowTitle("Change the goal" if goal else "New goal")
        self.setObjectName("page")
        self.setStyleSheet(
            stylesheet(palette) + f" QDialog#page {{ background: {palette.surface}; }}"
        )
        box = QVBoxLayout(self)
        box.setContentsMargins(SPACE_XL, SPACE_XL, SPACE_XL, SPACE_XL)
        box.setSpacing(SPACE_S)
        label = QLabel("CHANGE THE GOAL" if goal else "NEW GOAL")
        label.setObjectName("tiny")
        box.addWidget(label)
        self.name_field = QLineEdit(goal.name if goal else "")
        self.name_field.setToolTip("What you're saving for")
        self.name_field.setPlaceholderText("What are you saving for?")
        self.name_field.setMaxLength(MAX_NAME_LENGTH)
        self.name_field.setMinimumWidth(320)
        box.addWidget(self.name_field)
        self.target_field = QLineEdit(format_amount(goal.target) if goal else "")
        self.target_field.setToolTip("How much it takes")
        self.target_field.setPlaceholderText("How much? Such as 3,000")
        self.target_field.setMaxLength(20)
        box.addWidget(self.target_field)

        when = QHBoxLayout()
        when.setSpacing(SPACE_S)
        self.day_button = QPushButton("")
        set_kind(self.day_button, kind="picker")
        self.day_button.setToolTip(
            "Pick a day to reach it by: it shows how much a month that takes"
        )
        self.day_button.clicked.connect(lambda _checked=False: self.pick_day())
        self.clear_button = QPushButton("No day")
        self.clear_button.setToolTip("Save towards it with no day to reach it by")
        set_kind(self.clear_button, kind="link")
        self.clear_button.clicked.connect(lambda _checked=False: self.set_due(None))
        when.addWidget(self.day_button, 1)
        when.addWidget(self.clear_button)
        box.addLayout(when)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.setToolTip("Close without saving")
        set_kind(cancel, kind="secondary")
        cancel.clicked.connect(lambda _checked=False: self.reject())
        self.save_button = QPushButton("Save" if goal else "Set goal")
        self.save_button.setToolTip("Save the goal")
        set_kind(self.save_button, kind="primary")
        self.save_button.setDefault(True)
        self.save_button.clicked.connect(lambda _checked=False: self.save())
        buttons.addWidget(cancel)
        buttons.addWidget(self.save_button)
        box.addLayout(buttons)
        for field in (self.name_field, self.target_field):
            field.returnPressed.connect(self.save)
        self.set_due(self.due)

    def set_due(self, due: date | None) -> None:
        """Set (or clear, with ``None``) the day to reach it by."""
        self.due = due
        self.day_button.setText(f"Reach it by {due:%d %B %Y}  ▾" if due else f"{NO_DAY}  ▾")
        self.clear_button.setVisible(due is not None)

    def pick_day(self) -> None:
        """Ask for the day on a calendar."""
        picker = DatePicker(
            self, self.host.colours, selected=self.due, today=self.host.book.today(),
            title="REACH IT BY",
        )  # fmt: skip
        picked = picker.ask(self.day_button.mapToGlobal(self.day_button.rect().bottomLeft()))
        if picked is not None:
            self.set_due(picked)

    def save(self) -> None:
        """Set or change the goal and close; keep the window open if it can't be saved."""
        name, target = self.name_field.text(), self.target_field.text()
        goals = self.host.book.goals
        if self.goal is None:
            saved = self.host.call(goals.add_goal, name, target, self.due)
        else:
            saved = self.host.call(goals.change_goal, self.goal.id, name, target, self.due)
        if saved is not None:
            self.accept()
