"""The windows for a quest and a step (Qt): start or change a quest, add or change a step.

The service checks what's typed: a refusal is said in the status line, and the
window stays open with what was typed.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from numbergoup.design import SPACE_S, SPACE_XL
from numbergoup.domain.quest_board import (
    MAX_QUEST_TITLE,
    MAX_STAGE,
    MAX_STEP_TITLE,
    MAX_SUMMARY,
    QuestState,
    Step,
)
from numbergoup.ui_qt.style import set_kind, stylesheet
from numbergoup.ui_qt.widgets.tip import card

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import QuestBoardHost


class _Window(QDialog):
    """A small window with a heading, fields, and Cancel and a save button."""

    def __init__(self, host: QuestBoardHost, title: str, save_text: str) -> None:
        super().__init__(host.dialog_parent())
        self.host = host
        palette = host.colours
        self.setWindowTitle(title)
        self.setObjectName("page")
        self.setStyleSheet(
            stylesheet(palette) + f" QDialog#page {{ background: {palette.surface}; }}"
        )
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(SPACE_XL, SPACE_XL, SPACE_XL, SPACE_XL)
        self.box.setSpacing(SPACE_S)
        label = QLabel(title.upper())
        label.setObjectName("tiny")
        self.box.addWidget(label)
        self._save_text = save_text

    def line(self, text: str, placeholder: str, limit: int) -> QLineEdit:
        """Add a one-line field."""
        field = QLineEdit(text)
        field.setPlaceholderText(placeholder)
        field.setMaxLength(limit)
        field.setMinimumWidth(380)
        field.returnPressed.connect(self.save)
        self.box.addWidget(field)
        return field

    def finish(self) -> None:
        """Add the buttons at the bottom."""
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton("Cancel")
        set_kind(cancel, kind="secondary")
        cancel.clicked.connect(lambda _checked=False: self.reject())
        self.save_button = QPushButton(self._save_text)
        set_kind(self.save_button, kind="primary")
        self.save_button.setDefault(True)
        self.save_button.clicked.connect(lambda _checked=False: self.save())
        buttons.addWidget(cancel)
        buttons.addWidget(self.save_button)
        self.box.addLayout(buttons)

    def save(self) -> None:
        """Save what's typed and close (each window says how)."""
        raise NotImplementedError


class QuestDialog(_Window):
    """Start a new quest, or change ``state``'s title and what it's for."""

    def __init__(self, host: QuestBoardHost, state: QuestState | None = None) -> None:
        """Build the window, filled in from ``state`` when changing a quest."""
        super().__init__(
            host, "Change the quest" if state else "New quest", "Save" if state else "Start"
        )
        self.state = state
        self.made: int | None = None
        """The new quest's id, once started."""
        quest = state.quest if state else None
        self.title_field = self.line(
            quest.title if quest else "", "What's the quest? Such as Launch the coffee cart",
            MAX_QUEST_TITLE,
        )  # fmt: skip
        self.summary_field = self.line(
            quest.summary if quest else "", "What it's for (optional)", MAX_SUMMARY
        )
        self.finish()

    def save(self) -> None:
        """Start or change the quest and close; keep the window open if it can't be saved."""
        title, summary = self.title_field.text(), self.summary_field.text()
        board = self.host.book.quest_board
        if self.state is None:
            made = self.host.call(board.create, title, summary)
            if made is None:
                return
            self.made = made.quest.id
        elif self.host.call(board.change, self.state.quest.id, title, summary) is None:
            return
        self.accept()


class StepDialog(_Window):
    """Add a step to ``state``'s quest (in a stage picked or typed), or change ``step``."""

    def __init__(self, host: QuestBoardHost, state: QuestState, step: Step | None = None) -> None:
        """Build the window, filled in from ``step`` when changing one."""
        super().__init__(
            host, "Change the step" if step else "New step", "Save" if step else "Add"
        )
        self.state = state
        self.step = step
        self.stage_field = QComboBox()
        self.stage_field.setEditable(True)
        self.stage_field.addItems([stage.name for stage in state.stages if stage.name])
        self.stage_field.setCurrentIndex(self.stage_field.count() - 1)
        self.stage_field.setToolTip(
            card(host.colours, "Stage", details=("Pick one, or type a new one",))
        )
        line = self.stage_field.lineEdit()
        if line is not None:
            line.setPlaceholderText("Stage (optional), such as M1 Credit health")
            line.setMaxLength(MAX_STAGE)
        self.stage_field.setVisible(step is None)  # a step stays in its stage
        self.box.addWidget(self.stage_field)
        self.title_field = self.line(step.title if step else "", "The step", MAX_STEP_TITLE)
        self.details_field = QPlainTextEdit(step.details if step else "")
        self.details_field.setPlaceholderText("Details (optional): where to look, who to ask")
        self.details_field.setFixedHeight(110)
        self.box.addWidget(self.details_field)
        self.finish()
        self.title_field.setFocus()

    def save(self) -> None:
        """Add or change the step and close; keep the window open if it can't be saved."""
        title, details = self.title_field.text(), self.details_field.toPlainText()
        board = self.host.book.quest_board
        if self.step is None:
            stage = self.stage_field.currentText()
            saved = self.host.call(board.add_step, self.state.quest.id, title, details, stage)
        else:
            saved = self.host.call(board.change_step, self.step.id, title, details)
        if saved is not None:
            self.accept()
