"""A quest's page (Qt): its milestones and steps, in the panels' place, to tick off one by one.

The Quest Board opens it. At the top are the way back, the quest's title, and
**Main Quest** (its next step then shows on the daily board), **+ Step**,
**Export**, **Craft** (reshape it in Quest Craft) and **Delete**; below, what it's
for and how far along it is, then each milestone with its steps. Ticking a step
earns XP (with a bonus for reaching a milestone, and more for the whole quest),
shown rising from it; un-ticking takes it back. Steps are ticked in any order but
locked ones (see :func:`~numbergoup.domain.quest_board.lock`); a step's right-click
marks it as a milestone step or critical. A right-click on a milestone's heading
sets its day, track and whether it's critical; when milestones have tracks, a
picker shows one track at a time. Esc returns to the Town Square.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QAction, QKeyEvent
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from numbergoup.design import SPACE_M, SPACE_XL
from numbergoup.domain.errors import UserError
from numbergoup.domain.quest_board import (
    STAGE_BONUS,
    STEP_XP,
    QuestState,
    Stage,
    Step,
    lock,
    quest_bonus,
)
from numbergoup.ui_qt.quest_board.craft import CraftDialog
from numbergoup.ui_qt.quest_board.dialogs import StageDialog, StepDialog
from numbergoup.ui_qt.quest_board.files import export_quest
from numbergoup.ui_qt.quest_board.marks import add_marks
from numbergoup.ui_qt.quest_board.step_row import StepRow
from numbergoup.ui_qt.rewards import reward
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.widgets.row_list import RowList, faint
from numbergoup.ui_qt.widgets.tip import card
from numbergoup.wording.quest_board import (
    MAIN_QUEST,
    NO_STEPS,
    milestone_text,
    progress_text,
    stage_hints,
    stage_text,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from numbergoup.ui_qt.host import QuestPageHost

BAR_STEPS = 1000
ALL_TRACKS = "All tracks"


class QuestPage(QWidget):
    """One quest, full size: its milestones and steps, to add to, export, reshape or delete."""

    def __init__(self, host: QuestPageHost, parent: QWidget | None = None) -> None:
        """Build the page; :meth:`show_quest` fills it."""
        super().__init__(parent)
        self.host = host
        self.state: QuestState | None = None
        self._shape: tuple[object, ...] | None = None
        """What the rows show that a tick doesn't change: when it's the same, they're kept."""
        self._drawn: list[tuple[QLabel | None, list[StepRow]]] = []
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)

        top = QHBoxLayout()
        top.setSpacing(8)
        self.back = self._button("‹ The Town Square", host.close_quest, "secondary")
        self.back.setToolTip("Back to the Town Square (Esc)")
        self.title = QLabel("")
        self.title.setObjectName("pageTitle")
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        top.addWidget(self.back)
        top.addWidget(self.title, 1)
        self.main_button = self._button("", self.toggle_main, "secondary")
        self.main_button.setCheckable(True)
        top.addWidget(self.main_button)
        self.add_button = self._button("+ Step", self.add_step, "primary")
        self.add_button.setToolTip("Add a step to the quest")
        self.export_button = self._button("Export", self.export, "secondary")
        self.export_button.setToolTip("Save the quest as a quest file, to keep or share")
        self.change_button = self._button("⚒ Craft", self.change, "secondary")
        self.change_button.setToolTip(
            card(
                host.colours,
                "Craft",
                details=("Reshape it: its name, milestones and steps",),
                hint="What's ticked stays ticked.",
            )
        )
        self.delete_button = self._button("Delete", self.delete, "danger")
        self.delete_button.setToolTip("Delete the quest and its steps (it asks first)")
        for button in (self.add_button, self.export_button, self.change_button):
            top.addWidget(button)
        top.addWidget(self.delete_button)
        outer.addLayout(top)

        panel = QFrame()
        panel.setObjectName("card")
        box = QVBoxLayout(panel)
        box.setContentsMargins(SPACE_XL, SPACE_M, SPACE_XL, SPACE_M)
        box.setSpacing(8)
        self.summary = QLabel("")
        self.summary.setObjectName("subtitle")
        self.summary.setWordWrap(True)
        self.summary.setTextFormat(Qt.TextFormat.PlainText)
        box.addWidget(self.summary)
        self.progress = QLabel("")
        self.progress.setObjectName("goalShare")
        box.addWidget(self.progress)
        self.bar = QProgressBar()
        self.bar.setObjectName("goal")
        self.bar.setTextVisible(False)
        self.bar.setRange(0, BAR_STEPS)
        box.addWidget(self.bar)
        self.track_picker = QComboBox()
        self.track_picker.setToolTip(
            card(
                host.colours,
                "Tracks",
                details=("Show the milestones on one track, or all of them",),
                flavour="Two roads, one traveller.",
            )
        )
        self.track_picker.currentTextChanged.connect(lambda _text: self._draw_steps())
        box.addWidget(self.track_picker, 0, Qt.AlignmentFlag.AlignLeft)
        self.list = RowList()
        box.addWidget(self.list, 1)
        outer.addWidget(panel, 1)

    @staticmethod
    def _button(text: str, command: object, kind: str) -> QPushButton:
        button = QPushButton(text)
        set_kind(button, kind=kind)
        button.clicked.connect(lambda _checked=False: command())  # type: ignore[operator]
        return button

    def opened(self) -> None:
        """Take the keyboard, so Esc goes back."""
        self.setFocus()

    # ----- showing -----

    def show_quest(self, quest_id: int) -> None:
        """Show the quest ``quest_id``."""
        self.state = self.host.book.quest_board.quest(quest_id)
        self._draw()

    def refresh(self) -> None:
        """Redraw the quest from the profile; go back if it's gone (deleted on another device)."""
        if self.state is None:
            return
        try:
            self.show_quest(self.state.quest.id)
        except UserError:
            self.state = None
            self.host.close_quest()

    def step_rows(self) -> list[StepRow]:
        """Return the steps' rows shown (for tests)."""
        return [row for row in self.list.rows() if isinstance(row, StepRow)]

    def _draw(self) -> None:
        state = self.state
        if state is None:
            return
        self.title.setText(state.quest.title)
        main = self.host.book.quest_board.is_main(state.quest.id)
        self.main_button.setChecked(main)
        self.main_button.setText(f"⚔ {MAIN_QUEST}" if main else f"☆ Make it the {MAIN_QUEST}")
        self.main_button.setVisible(not state.finished)
        self.main_button.setToolTip(
            card(
                self.host.colours,
                MAIN_QUEST,
                details=("Its next step shows above the daily tasks, to do among them",),
                hint="Click again to stop." if main else "Only one quest at a time.",
                flavour="Every hero has one road that matters most.",
            )
        )
        self.summary.setText(state.quest.summary)
        self.summary.setVisible(bool(state.quest.summary))
        self.progress.setText(progress_text(state))
        self.bar.setValue(round(state.fraction * BAR_STEPS))
        set_kind(self.bar, reached=state.finished)
        explained = card(
            self.host.colours,
            f"{round(state.fraction * 100)}% done",
            kind="Quest progress",
            details=(progress_text(state),),
            effects=(
                f"+{STEP_XP} XP a step",
                f"+{STAGE_BONUS} XP a milestone reached",
                f"+{quest_bonus(state.total)} XP for the whole quest",
            ),
        )
        self.progress.setToolTip(explained)
        self.bar.setToolTip(explained)
        tracks = sorted({stage.track for stage in state.stages if stage.track})
        shown = self.track_picker.currentText()
        self.track_picker.blockSignals(True)
        self.track_picker.clear()
        self.track_picker.addItems([ALL_TRACKS, *tracks])
        self.track_picker.setCurrentText(shown if shown in tracks else ALL_TRACKS)
        self.track_picker.blockSignals(False)
        self.track_picker.setVisible(bool(tracks))
        self._draw_steps()

    def _draw_steps(self) -> None:
        """Draw the milestones and steps; after a tick, only change the rows that show it.

        Building a long quest's rows again for each tick was slow, so the rows are
        kept while the milestones, steps and their words are the same (``_shape``).
        """
        state = self.state
        if state is None:
            return
        track = self.track_picker.currentText()
        stages = [s for s in state.stages if track in ("", ALL_TRACKS) or s.track == track]
        headed = len(state.stages) > 1
        shape = (
            headed,
            tuple(
                (
                    stage.name,
                    tuple((s.id, s.title, s.details, s.notes) for s in stage.steps),
                )
                for stage in stages
            ),
        )
        if shape == self._shape:
            for (heading, step_rows), stage in zip(self._drawn, stages, strict=True):
                if heading is not None:
                    self._show_heading(heading, stage)
                for row, step in zip(step_rows, stage.steps, strict=True):
                    row.show_state(step, lock(state, step.id))
            return
        self._shape = shape
        self._drawn = []
        rows: list[QWidget] = []
        for stage in stages:
            heading = self._heading(stage) if stage.name or headed else None
            step_rows = [
                StepRow(step, self.toggle, self.step_menu, self.host.colours, lock(state, step.id))
                for step in stage.steps
            ]
            self._drawn.append((heading, step_rows))
            rows += [*([heading] if heading is not None else []), *step_rows]
        self.list.show_rows(rows or [faint(NO_STEPS)])

    def _heading(self, stage: Stage) -> QLabel:
        heading = QLabel()
        heading.setObjectName("stageHeading")
        heading.setTextFormat(Qt.TextFormat.PlainText)
        heading.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        name = stage.name
        heading.customContextMenuRequested.connect(lambda _at: self._edit_stage(name))
        self._show_heading(heading, stage)
        return heading

    def _show_heading(self, heading: QLabel, stage: Stage) -> None:
        heading.setText(stage_text(stage))
        heading.setToolTip(
            card(
                self.host.colours,
                stage.name or "Steps",
                kind="A milestone" if stage.milestone else "Steps in no milestone",
                details=stage_hints(stage),
                effects=(f"+{STAGE_BONUS} XP when every step is done",),
                hint="Right-click to set its day, its track, and if it's critical.",
            )
        )

    def _edit_stage(self, name: str) -> None:
        """Open the window for the milestone ``name``'s day and track, as it is now."""
        state = self.state
        stage = next((s for s in state.stages if s.name == name), None) if state else None
        if state is not None and stage is not None:
            StageDialog(self.host, state, stage).exec()

    # ----- steps -----

    def toggle(self, row: StepRow, done: bool) -> None:
        """Tick a step off (and show what it earned), or put it back to do."""
        board = self.host.book.quest_board
        if not done:
            self.host.call(board.untick, row.step.id)
            return
        origin = row.box.mapTo(self, QPoint(row.box.width() + 8, 0))
        outcome = self.host.call(board.tick, row.step.id)
        if outcome is None:
            row.box.setChecked(False)  # refused (a sealed milestone, say): leave it unticked
            return
        finishes = outcome.quest_milestone
        colours = self.host.colours
        reward(self, origin, outcome, colours, self.host.sounds, big=finishes is not None)
        if finishes is not None:
            self.host.say(milestone_text(outcome), seconds=4)

    def toggle_main(self) -> None:
        """Make this the Main Quest, or stop it being one."""
        state = self.state
        if state is None:
            return
        board = self.host.book.quest_board
        main = board.is_main(state.quest.id)
        if self.host.call(board.set_main, None if main else state.quest.id) is not None:
            self.host.say(
                f"“{state.quest.title}” is no longer the {MAIN_QUEST}."
                if main
                else f"“{state.quest.title}” is the {MAIN_QUEST}: its next step is on the board."
            )
        self._draw()

    def add_step(self) -> None:
        """Open the window for adding a step."""
        if self.state is not None:
            StepDialog(self.host, self.state).exec()

    def step_menu(self, point: QPoint, step: Step) -> None:
        """Offer changing or deleting ``step``."""
        state = self.state
        if state is None:
            return
        menu = QMenu(self)
        board = self.host.book.quest_board
        stage = next(found for found in state.stages if step in found.steps)
        commands: list[tuple[str, Callable[[], object]]] = [
            ("Change, or keep notes…", lambda: StepDialog(self.host, state, step).exec())
        ]
        if stage.milestone:
            commands.append(
                ("Milestone's settings…", lambda: StageDialog(self.host, state, stage).exec())
            )
        commands.append(("Delete", lambda: self.host.call(board.delete_step, step.id)))
        for label, command in commands:
            action = QAction(label, menu)
            action.triggered.connect(lambda _checked=False, run=command: run())
            menu.addAction(action)
        add_marks(menu, board, self.host.call, step)
        menu.exec(point)

    # ----- the quest -----

    def export(self) -> None:
        """Save the quest as a quest file, where the user picks."""
        if self.state is not None:
            export_quest(self.host, self.state)

    def change(self) -> None:
        """Open Quest Craft on the quest, to reshape it."""
        if self.state is not None:
            CraftDialog(self.host, self.state).exec()

    def delete(self) -> None:
        """Delete the quest and its steps once that's confirmed, and go back."""
        state = self.state
        if state is None:
            return
        answer = QMessageBox.question(
            self.host.dialog_parent(), "Delete the quest",
            f"Delete “{state.quest.title}” and its {state.total} steps? "
            "The XP its steps earned goes too.",
        )  # fmt: skip
        if answer != QMessageBox.StandardButton.Yes:
            return
        if self.host.call(self.host.book.quest_board.delete, state.quest.id) is not None:
            self.state = None
            self.host.say(f"Deleted the quest “{state.quest.title}”.")
            self.host.close_quest()

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 - Qt's name
        """Go back to the Town Square on Esc."""
        if event.key() == Qt.Key.Key_Escape:
            self.host.close_quest()
            event.accept()
        else:
            super().keyPressEvent(event)
