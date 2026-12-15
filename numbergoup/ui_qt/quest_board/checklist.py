"""A quest's checklist in the Quest Board panel (Qt), for the mini window: tick steps in place.

Clicking a quest in the mini window's Quest Board shows this in the list's place, not
the full page: the quest's title and bar, and its milestones and steps, scrolled to
the milestone of the first step still to do. Its **Quests** (back to the list) and
**⤢ Full page** (the quest's page, on purpose) buttons go where the panel puts them:
in its banner. Ticking a step earns XP as on the full page; a right-click
changes the step, its notes or its marks. Changing milestones, the Main Quest, exporting and
deleting stay on the full page.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QKeyEvent
from PySide6.QtWidgets import (
    QLabel,
    QMenu,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from numbergoup.design import SPACE_S, SPACE_XS
from numbergoup.domain.errors import UserError
from numbergoup.domain.quest_board import QuestState, Stage, Step, lock
from numbergoup.ui_qt.quest_board.dialogs import StepDialog
from numbergoup.ui_qt.quest_board.marks import add_marks
from numbergoup.ui_qt.quest_board.step_row import StepRow
from numbergoup.ui_qt.rewards import reward
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.widgets.row_list import RowList, faint
from numbergoup.ui_qt.widgets.tip import card
from numbergoup.wording.quest_board import (
    NO_STEPS,
    milestone_text,
    progress_text,
    stage_hints,
    stage_text,
)

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import QuestPageHost

BAR_STEPS = 1000
BACK = "‹ Quests"
FULL_PAGE = "⤢ Full page"


def _words(stage: Stage) -> tuple[tuple[object, ...], ...]:
    """Return what ``stage``'s rows show that a tick doesn't change."""
    return tuple((s.id, s.title, s.details, s.notes) for s in stage.steps)


class QuestChecklist(QWidget):
    """One quest's milestones and steps, small, to tick off without leaving the panel."""

    closed = Signal()
    """Asked to go back to the list of quests."""

    def __init__(self, host: QuestPageHost, parent: QWidget | None = None) -> None:
        """Build it empty; :meth:`show_quest` fills it."""
        super().__init__(parent)
        self.host = host
        self.state: QuestState | None = None
        self._shape: tuple[object, ...] | None = None
        """What the rows show that a tick doesn't change: when it's the same, they're kept."""
        self._drawn: list[tuple[QLabel | None, list[StepRow]]] = []
        self._pending: StepRow | None = None
        """The step to keep in view until the user scrolls: rows settle after a draw."""
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(SPACE_S)
        self.back = self._button(BACK, self.closed.emit, "Back to the list of quests (Esc)")
        self.full = self._button(
            FULL_PAGE, self.open_full, "Open the quest's full page, to change its milestones"
        )

        self.title = QLabel("")
        self.title.setObjectName("cardTitle")
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        self.title.setWordWrap(True)
        box.addWidget(self.title)
        self.progress = QLabel("")
        self.progress.setObjectName("goalShare")
        box.addWidget(self.progress)
        self.bar = QProgressBar()
        self.bar.setObjectName("goal")
        self.bar.setTextVisible(False)
        self.bar.setRange(0, BAR_STEPS)
        box.addWidget(self.bar)
        box.addSpacing(SPACE_XS)
        self.list = RowList()
        bar = self.list.verticalScrollBar()
        bar.rangeChanged.connect(lambda _low, _high: self._catch_up())
        bar.actionTriggered.connect(lambda _action: self._stop_catching_up())
        box.addWidget(self.list, 1)

    @staticmethod
    def _button(text: str, command: object, tip: str) -> QPushButton:
        button = QPushButton(text)
        set_kind(button, kind="secondary", size="small")
        button.setToolTip(tip)
        button.clicked.connect(lambda _checked=False: command())  # type: ignore[operator]
        return button

    # ----- showing -----

    def show_quest(self, quest_id: int) -> None:
        """Show the quest ``quest_id``, scrolled to the first step still to do."""
        self.state = self.host.book.quest_board.quest(quest_id)
        self._shape = None
        self._pending = None
        self._draw()
        self.list.verticalScrollBar().setValue(0)
        QTimer.singleShot(0, self.scroll_to_current)
        self.setFocus()

    def refresh(self) -> None:
        """Redraw from the profile; go back to the list if the quest is gone."""
        if self.state is None:
            return
        try:
            self.state = self.host.book.quest_board.quest(self.state.quest.id)
        except UserError:
            self.state = None
            self.closed.emit()
            return
        self._draw()

    def step_rows(self) -> list[StepRow]:
        """Return the steps' rows shown, in order."""
        return [row for row in self.list.rows() if isinstance(row, StepRow)]

    def current_row(self) -> StepRow | None:
        """Return the row of the first step still to do, or ``None`` once it's finished."""
        step = self.state.next_step if self.state is not None else None
        return next((row for row in self.step_rows() if step and row.step.id == step.id), None)

    def scroll_to_current(self) -> None:
        """Scroll so the milestone of the first step still to do starts at the top."""
        self._pending = self.current_row()
        holder = self.list.widget()
        layout = holder.layout() if holder is not None else None
        if layout is not None:
            layout.activate()
        self._catch_up()

    def _catch_up(self) -> None:
        """Scroll to the step :meth:`scroll_to_current` asked for, as the rows settle.

        Rows wrap their words to the width they get, so where a milestone starts moves
        after a draw; this runs again each time the list's height changes, until the
        user scrolls.
        """
        row = self._pending
        if row is None:
            return
        heading = next(
            (found for found, rows in self._drawn if row in rows and found is not None), None
        )
        bottom = row.y() + row.height() + SPACE_S
        fits = heading is not None and bottom - heading.y() <= self.list.viewport().height()
        self.list.verticalScrollBar().setValue(heading.y() if fits and heading else row.y())

    def _stop_catching_up(self) -> None:
        self._pending = None

    def _draw(self) -> None:
        state = self.state
        if state is None:
            return
        self.title.setText(state.quest.title)
        self.progress.setText(progress_text(state))
        self.bar.setValue(round(state.fraction * BAR_STEPS))
        set_kind(self.bar, reached=state.finished)
        headed = len(state.stages) > 1
        shape = (headed, tuple((stage.name, _words(stage)) for stage in state.stages))
        if shape == self._shape:  # only ticks changed: keep the rows (and the scroll)
            for (heading, rows), stage in zip(self._drawn, state.stages, strict=True):
                if heading is not None:
                    self._show_heading(heading, stage)
                for row, step in zip(rows, stage.steps, strict=True):
                    row.show_state(step, lock(state, step.id))
            return
        self._shape = shape
        self._pending = None
        self._drawn = []
        shown: list[QWidget] = []
        for stage in state.stages:
            heading = self._heading(stage) if stage.name or headed else None
            rows = [
                StepRow(step, self.toggle, self.step_menu, self.host.colours, lock(state, step.id))
                for step in stage.steps
            ]
            self._drawn.append((heading, rows))
            shown += [*([heading] if heading is not None else []), *rows]
        self.list.show_rows(shown or [faint(NO_STEPS)])

    def _heading(self, stage: Stage) -> QLabel:
        heading = QLabel()
        heading.setObjectName("stageHeading")
        heading.setTextFormat(Qt.TextFormat.PlainText)
        heading.setWordWrap(True)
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
                hint="Its day, track and if it's critical are set on the full page.",
            )
        )

    # ----- steps -----

    def toggle(self, row: StepRow, done: bool) -> None:
        """Tick a step off (and show what it earned), or put it back to do."""
        board = self.host.book.quest_board
        if not done:
            self.host.call(board.untick, row.step.id)
            return
        origin = row.box.mapTo(self, QPoint(row.box.width() + SPACE_S, 0))
        outcome = self.host.call(board.tick, row.step.id)
        if outcome is None:
            row.box.setChecked(False)  # refused (a sealed stage, say): leave it unticked
            return
        finishes = outcome.quest_milestone
        reward(self, origin, outcome, self.host.colours, self.host.sounds, big=bool(finishes))
        if finishes is not None:
            self.host.say(milestone_text(outcome), seconds=4)

    def step_menu(self, point: QPoint, step: Step) -> None:
        """Offer changing ``step`` or its notes, or opening the full page."""
        state = self.state
        if state is None:
            return
        menu = QMenu(self)
        for label, command in (
            ("Change, or keep notes…", lambda: StepDialog(self.host, state, step).exec()),
            ("Open the full page", self.open_full),
        ):
            action = QAction(label, menu)
            action.triggered.connect(lambda _checked=False, run=command: run())
            menu.addAction(action)
        add_marks(menu, self.host.book.quest_board, self.host.call, step)
        menu.exec(point)

    def open_full(self) -> None:
        """Open the quest's full page (in the mini window, that goes back to full view)."""
        if self.state is not None:
            self.host.open_quest(self.state.quest.id)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 - Qt's name
        """Go back to the list on Esc."""
        if event.key() == Qt.Key.Key_Escape:
            self.closed.emit()
            event.accept()
        else:
            super().keyPressEvent(event)
