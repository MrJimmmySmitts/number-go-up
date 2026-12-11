"""The Main Quest's strip on the daily board (Qt): the quest's next step, to tick off today.

A quest made the Main Quest (from its page) shows here above the daily tasks, so
a big job moves a step at a time among the everyday ones. **Done** ticks the step
off, with the quest's own reward; clicking the words opens the quest's page. It
hides when there's no Main Quest, or the full version (which has the Quest
Board) isn't unlocked.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from numbergoup.design import SPACE_M, SPACE_S, SPACE_XS
from numbergoup.licensing import Feature
from numbergoup.ui_qt.rewards import reward
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.widgets.elided import ElidedLabel
from numbergoup.ui_qt.widgets.tip import card
from numbergoup.wording.quest_board import MAIN_QUEST, milestone_text, share_text, step_xp

if TYPE_CHECKING:
    from numbergoup.domain.quest_board import QuestState, Step
    from numbergoup.ui_qt.host import MainQuestHost


class MainQuestStrip(QFrame):
    """The Main Quest's next step, with **Done**; :meth:`refresh` redraws it."""

    def __init__(self, host: MainQuestHost, parent: QWidget | None = None) -> None:
        """Build the strip (hidden until there's a Main Quest)."""
        super().__init__(parent)
        self.host = host
        self.state: QuestState | None = None
        self.step: Step | None = None
        self.setObjectName("questRow")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        row = QHBoxLayout(self)
        row.setContentsMargins(SPACE_M, SPACE_S, SPACE_M, SPACE_S)
        row.setSpacing(SPACE_S)
        words = QVBoxLayout()
        words.setSpacing(SPACE_XS)
        self.label = QLabel("")
        self.label.setObjectName("tiny")
        self.title = ElidedLabel("")
        self.title.setObjectName("goalName")
        words.addWidget(self.label)
        words.addWidget(self.title)
        row.addLayout(words, 1)
        self.done = QPushButton("✓ Done")
        set_kind(self.done, kind="primary", size="small")
        self.done.clicked.connect(lambda _checked=False: self.tick())
        row.addWidget(self.done)
        self.refresh()

    def refresh(self) -> None:
        """Show the Main Quest's next step, or hide when there's none to show."""
        book = self.host.book
        state = book.quest_board.main() if book.licence.has(Feature.QUEST_BOARD) else None
        step = state.next_step if state is not None else None
        self.state, self.step = state, step
        self.setVisible(step is not None)
        if state is None or step is None:
            return
        colours = self.host.colours
        self.label.setText(f"⚔ {MAIN_QUEST.upper()} · {state.quest.title}  ·  {share_text(state)}")
        self.title.setText(step.title)
        self.setToolTip(
            card(
                colours,
                step.title,
                kind=f"{MAIN_QUEST}: {state.quest.title}",
                details=(step.details,) if step.details else (),
                hint="Click to open the quest.",
                flavour="The road is long; today asks only for this step.",
            )
        )
        self.done.setToolTip(card(colours, "Tick it off", effects=(f"+{step_xp(step)} XP",)))

    def tick(self) -> None:
        """Tick the step off, with the quest's reward."""
        step = self.step
        if step is None:
            return
        page = self.window()
        origin = self.done.mapTo(page, QPoint(0, 0))
        outcome = self.host.call(self.host.book.quest_board.tick, step.id)
        if outcome is None:
            return
        milestone = outcome.quest_milestone
        host = self.host
        reward(page, origin, outcome, host.colours, host.sounds, big=milestone is not None)
        if milestone is not None:
            host.say(milestone_text(outcome), seconds=4)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Open the quest's page on a left click."""
        if event.button() == Qt.MouseButton.LeftButton and self.state is not None:
            self.host.open_quest(self.state.quest.id)
            event.accept()
        else:
            super().mouseReleaseEvent(event)
