"""The Bounty Board's first column (Qt): the Main Quest's current stage, or today's challenges.

With a Main Quest (made one from its page, in the full version), the column shows
the quest, how far along it is, and every open step of the stage it's on, each
with a ✓ to tick it off (with the quest's own reward). Clicking the quest's name
opens its page. A small switch at the top peeks at today's challenges instead.
Without a Main Quest the column is the challenges, with a button for a new set.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from numbergoup.design import SPACE_M, SPACE_S, SPACE_XS
from numbergoup.licensing import Feature
from numbergoup.ui_qt.gallery.task_card import CARD_HEIGHT, TaskCard
from numbergoup.ui_qt.rewards import reward
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.widgets.row_list import RowList
from numbergoup.ui_qt.widgets.tip import card
from numbergoup.ui_qt.widgets.view_switch import ViewSwitch
from numbergoup.wording.quest_board import MAIN_QUEST, milestone_text, share_text, step_xp

if TYPE_CHECKING:
    from numbergoup.domain.quest_board import QuestState, Stage, Step
    from numbergoup.ui_qt.host import BoardHost

QUEST, CHALLENGES = "quest", "challenges"
SIDES = {QUEST: "Quest", CHALLENGES: "Challenges"}
SIDE_TIPS = {
    QUEST: "The Main Quest's stage you're on, a step at a time",
    CHALLENGES: "Today's challenges: a fresh set each day",
}
BAR_STEPS = 1000
ALL_DONE = "Every challenge done today.\nA new set comes at midnight."
NONE_YET = "No challenges today.\nAdd a few tasks and some will be picked."


def current_stage(state: QuestState) -> Stage | None:
    """Return the first stage with a step still to do, or ``None`` once it's finished."""
    return next((stage for stage in state.stages if not stage.finished), None)


class StepRow(QFrame):
    """One open step of the Main Quest, with ✓ to tick it off."""

    def __init__(self, column: QuestColumn, step: Step) -> None:
        """Show ``step``; ✓ asks ``column`` to tick it."""
        super().__init__()
        self.step = step
        self.setObjectName("questRow")
        row = QHBoxLayout(self)
        row.setContentsMargins(SPACE_M, SPACE_S, SPACE_S, SPACE_S)
        row.setSpacing(SPACE_S)
        mark = "⚑ " if step.gate else ""
        self.title = QLabel(f"{mark}{step.title}")
        self.title.setWordWrap(True)
        row.addWidget(self.title, 1)
        self.done = QPushButton("✓")
        set_kind(self.done, kind="primary", size="small")
        self.done.clicked.connect(lambda _checked=False: column.tick(self))
        row.addWidget(self.done)
        colours = column.host.colours
        details = tuple(text for text in (step.details, step.notes) if text)
        kind = "Checkpoint: it opens the stages after it" if step.gate else "Quest step"
        tip = card(
            colours,
            step.title,
            kind=kind,
            details=details,
            effects=(f"+{step_xp(step)} XP",),
            hint="Press ✓ when it's done.",
            flavour="The road is long; today asks only for this step.",
        )
        self.setToolTip(tip)
        self.done.setToolTip(card(colours, "Tick it off", effects=(f"+{step_xp(step)} XP",)))


class QuestColumn(QWidget):
    """The Main Quest's current stage, or today's challenges; :meth:`refresh` redraws it."""

    def __init__(self, host: BoardHost, parent: QWidget | None = None) -> None:
        """Build the column; it shows the Main Quest if there is one."""
        super().__init__(parent)
        self.host = host
        self.book = host.book
        self.state: QuestState | None = None
        self.side = QUEST
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(SPACE_S)
        self.switch = ViewSwitch(QUEST, SIDES, SIDE_TIPS)
        self.switch.chosen.connect(self.show_side)
        box.addWidget(self.switch)
        self.stack = QStackedWidget()
        box.addWidget(self.stack, 1)
        self.stack.addWidget(self._build_quest())
        self.stack.addWidget(self._build_challenges())
        self.refresh()

    def _build_quest(self) -> QWidget:
        page = QWidget()
        box = QVBoxLayout(page)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(SPACE_XS)
        self.quest_title = QPushButton("")
        set_kind(self.quest_title, kind="link")
        self.quest_title.setToolTip("Open the quest's page: every stage and step")
        self.quest_title.clicked.connect(lambda _checked=False: self._open_quest())
        box.addWidget(self.quest_title, alignment=Qt.AlignmentFlag.AlignLeft)
        self.bar = QProgressBar()
        self.bar.setObjectName("goal")
        self.bar.setTextVisible(False)
        self.bar.setRange(0, BAR_STEPS)
        box.addWidget(self.bar)
        self.stage_label = QLabel("")
        self.stage_label.setObjectName("small")
        self.stage_label.setWordWrap(True)
        box.addWidget(self.stage_label)
        self.steps = RowList()
        box.addWidget(self.steps, 1)
        return page

    def _build_challenges(self) -> QWidget:
        page = QWidget()
        box = QVBoxLayout(page)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(SPACE_XS)
        top = QHBoxLayout()
        self.challenge_label = QLabel("")
        self.challenge_label.setObjectName("small")
        top.addWidget(self.challenge_label, 1)
        self.reroll = QPushButton("⟳ New set")
        self.reroll.setToolTip("Roll the dice for a new set of today's challenges")
        set_kind(self.reroll, kind="secondary", size="small")
        self.reroll.clicked.connect(lambda _checked=False: self._reroll())
        top.addWidget(self.reroll)
        box.addLayout(top)
        self.challenges = RowList()
        box.addWidget(self.challenges, 1)
        return page

    # ----- showing -----

    def show_side(self, side: str) -> None:
        """Show the Main Quest or the challenges (the quest only while there's one)."""
        if side not in SIDES:
            return
        self.side = side
        self.refresh()

    def refresh(self) -> None:
        """Redraw from the Main Quest and today's challenges."""
        book = self.book
        self.state = book.quest_board.main() if book.licence.has(Feature.QUEST_BOARD) else None
        self.switch.setVisible(self.state is not None)
        side = self.side if self.state is not None else CHALLENGES
        self.switch.show_view(side)
        if side == QUEST and self.state is not None:
            self._show_quest(self.state)
            self.stack.setCurrentIndex(0)
        else:
            self._show_challenges()
            self.stack.setCurrentIndex(1)

    def cards(self) -> list[TaskCard]:
        """Return the challenge cards showing now (none while the quest shows)."""
        if self.stack.currentIndex() != 1:
            return []
        return [row for row in self.challenges.rows() if isinstance(row, TaskCard)]

    def step_rows(self) -> list[StepRow]:
        """Return the Main Quest's step rows showing now."""
        return [row for row in self.steps.rows() if isinstance(row, StepRow)]

    def _show_quest(self, state: QuestState) -> None:
        self.quest_title.setText(f"{MAIN_QUEST.upper()} · {state.quest.title}  ›")
        self.bar.setValue(round(state.fraction * BAR_STEPS))
        self.bar.setToolTip(share_text(state))
        stage = current_stage(state)
        if stage is None:
            self.stage_label.setText(f"{share_text(state)}  ·  every step done")
            self.steps.show_rows([])
            return
        open_steps = [step for step in stage.steps if step.done is None]
        done = len(stage.steps) - len(open_steps)
        name = stage.name or "The quest"
        self.stage_label.setText(f"{name}  ·  {done} of {len(stage.steps)} done")
        self.steps.show_rows([StepRow(self, step) for step in open_steps])

    def _show_challenges(self) -> None:
        picks = self.book.challenges.today()
        # Finished challenges leave the column; Records lists them (with undo).
        states = [state for state in picks if not state.done_today]
        done = len(picks) - len(states)
        self.challenge_label.setText(f"{done} of {len(picks)} done" if done else "Today's picks")
        self.challenge_label.setToolTip("A new set of challenges is picked at midnight")
        rows: list[QWidget] = []
        for state in states:
            task = TaskCard(self.host, state)
            task.setFixedHeight(CARD_HEIGHT)
            rows.append(task)
        if not states:
            message = QLabel(ALL_DONE if picks else NONE_YET)
            message.setObjectName("small")
            rows.append(message)
        self.challenges.show_rows(rows)

    # ----- doing -----

    def tick(self, row: StepRow) -> None:
        """Tick ``row``'s step off, with the quest's reward."""
        page = self.window()
        origin = row.done.mapTo(page, QPoint(0, 0))
        outcome = self.host.call(self.book.quest_board.tick, row.step.id)
        if outcome is None:
            return
        milestone = outcome.quest_milestone
        host = self.host
        reward(page, origin, outcome, host.colours, host.sounds, big=milestone is not None)
        if milestone is not None:
            host.say(milestone_text(outcome), seconds=4)

    def _open_quest(self) -> None:
        if self.state is not None:
            self.host.open_quest(self.state.quest.id)

    def _reroll(self) -> None:
        if self.host.call(self.book.challenges.reroll) is not None:
            self.host.sounds.play("dice")
            self.host.say("A new set of challenges has been dealt.")
