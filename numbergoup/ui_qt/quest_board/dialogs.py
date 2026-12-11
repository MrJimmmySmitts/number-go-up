"""The windows for a quest, a step and a stage (Qt).

Start or change a quest; add or change a step (and whether it's a checkpoint, and
your notes on it); set a stage's day to reach it by and its track.

The service checks what's typed: a refusal is said in the status line, and the
window stays open with what was typed.
"""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from PySide6.QtWidgets import (
    QCheckBox,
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
    GATE_BONUS,
    MAX_QUEST_TITLE,
    MAX_STAGE,
    MAX_STEP_TITLE,
    MAX_SUMMARY,
    QuestState,
    Stage,
    Step,
)
from numbergoup.domain.quest_stages import MAX_TRACK
from numbergoup.ui_qt.style import set_kind, stylesheet
from numbergoup.ui_qt.widgets.date_picker import DatePicker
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
        field.setToolTip(placeholder)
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
        cancel.setToolTip("Close without saving")
        set_kind(cancel, kind="secondary")
        cancel.clicked.connect(lambda _checked=False: self.reject())
        self.save_button = QPushButton(self._save_text)
        self.save_button.setToolTip(f"{self._save_text}, and close")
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
        self.details_field.setToolTip(
            card(host.colours, "Details", details=("What the step needs: links, people, costs",))
        )
        self.box.addWidget(self.details_field)
        self.gate_box = QCheckBox("A checkpoint: the stages after it wait until it's done")
        self.gate_box.setChecked(step.gate if step else False)
        self.gate_box.setToolTip(
            card(
                host.colours,
                "Checkpoint",
                kind="A gate",
                details=("Later stages stay sealed until it's ticked off.",),
                effects=(f"+{GATE_BONUS} XP more when it's cleared",),
            )
        )
        self.box.addWidget(self.gate_box)
        self.notes_field = QPlainTextEdit(step.notes if step else "")
        self.notes_field.setPlaceholderText("Your notes: who you spoke to, quotes, answers…")
        self.notes_field.setFixedHeight(90)
        self.notes_field.setToolTip(
            card(host.colours, "Your notes", details=("Kept with the step; yours alone",))
        )
        self.notes_field.setVisible(step is not None)  # a new step has none yet
        self.box.addWidget(self.notes_field)
        self.finish()
        self.title_field.setFocus()

    def save(self) -> None:
        """Add or change the step and close; keep the window open if it can't be saved."""
        title, details = self.title_field.text(), self.details_field.toPlainText()
        gate = self.gate_box.isChecked()
        board = self.host.book.quest_board
        if self.step is None:
            stage = self.stage_field.currentText()
            saved = self.host.call(
                board.add_step, self.state.quest.id, title, details, stage, gate
            )
        else:
            saved = self.host.call(board.change_step, self.step.id, title, details, gate)
            if saved is not None and self.notes_field.toPlainText() != self.step.notes:
                saved = self.host.call(
                    board.set_notes, self.step.id, self.notes_field.toPlainText()
                )
        if saved is not None:
            self.accept()


class StageDialog(_Window):
    """Set the day a stage is to be reached by, and the track it's on."""

    def __init__(self, host: QuestBoardHost, state: QuestState, stage: Stage) -> None:
        """Build the window, filled in from ``stage``'s settings."""
        super().__init__(host, f"Stage: {stage.name}", "Save")
        self.state = state
        self.stage = stage
        self.due: date | None = stage.due
        when = QHBoxLayout()
        when.setSpacing(SPACE_S)
        self.day_button = QPushButton("")
        set_kind(self.day_button, kind="picker")
        self.day_button.setToolTip(
            card(host.colours, "Reach it by", details=("It shows on the Calendar",))
        )
        self.day_button.clicked.connect(lambda _checked=False: self.pick_day())
        self.clear_button = QPushButton("No day")
        set_kind(self.clear_button, kind="link")
        self.clear_button.setToolTip(card(host.colours, "No day", hint="Clears the day."))
        self.clear_button.clicked.connect(lambda _checked=False: self.set_due(None))
        when.addWidget(self.day_button, 1)
        when.addWidget(self.clear_button)
        self.box.addLayout(when)
        self.track_field = self.line(
            stage.track, "Track (optional), such as cart or it", MAX_TRACK
        )
        self.track_field.setToolTip(
            card(
                host.colours,
                "Track",
                details=("One word: stages on the same track can be shown on their own",),
            )
        )
        self.finish()
        self.set_due(self.due)

    def set_due(self, due: date | None) -> None:
        """Set (or clear, with ``None``) the day to reach the stage by."""
        self.due = due
        self.day_button.setText(f"Reach it by {due:%d %B %Y}  ▾" if due else "No day set  ▾")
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
        """Save the stage's settings and close; keep the window open if they can't be saved."""
        board = self.host.book.quest_board
        saved = self.host.call(
            board.set_stage,
            self.state.quest.id,
            self.stage.name,
            self.due,
            self.track_field.text(),
        )
        if saved is not None:
            self.accept()
