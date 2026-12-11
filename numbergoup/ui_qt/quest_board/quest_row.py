"""A quest's row on the Quest Board panel (Qt): its title, steps done, a bar and what's next.

Clicking anywhere on it opens the quest's page.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QProgressBar, QVBoxLayout
from sketchkit.palette import Palette

from numbergoup.design import SPACE_M, SPACE_S
from numbergoup.domain.quest_board import QUEST_BONUS, STAGE_BONUS, STEP_XP, QuestState
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.widgets.elided import ElidedLabel
from numbergoup.ui_qt.widgets.tip import card
from numbergoup.wording.quest_board import next_text, progress_text, share_text

BAR_STEPS = 1000


class QuestRow(QFrame):
    """One quest: its title and steps done, a bar of how far along, and the next step."""

    def __init__(self, state: QuestState, opened: Callable[[int], None], palette: Palette) -> None:
        """Show ``state`` in ``palette``; a click calls ``opened`` with the quest's id."""
        super().__init__()
        self.state = state
        self._opened = opened
        self.setObjectName("questRow")
        set_kind(self, reached=state.finished)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(
            card(
                palette,
                state.quest.title,
                kind="Quest",
                details=(progress_text(state),),
                effects=(
                    f"+{STEP_XP} XP a step",
                    f"+{STAGE_BONUS} XP a stage",
                    f"+{QUEST_BONUS} XP for the whole quest",
                ),
                hint="Click to open it.",
                flavour="Every great journey is a list of small steps.",
            )
        )
        box = QVBoxLayout(self)
        box.setContentsMargins(SPACE_M, SPACE_S, SPACE_M, SPACE_S)
        box.setSpacing(4)

        top = QHBoxLayout()
        top.setSpacing(8)
        self.title = ElidedLabel(state.quest.title)
        self.title.setObjectName("goalName")
        self.share = QLabel(share_text(state))
        self.share.setObjectName("goalShare")
        top.addWidget(self.title, 1)
        top.addWidget(self.share)
        box.addLayout(top)

        self.bar = QProgressBar()
        self.bar.setObjectName("goal")
        self.bar.setTextVisible(False)
        self.bar.setRange(0, BAR_STEPS)
        self.bar.setValue(round(state.fraction * BAR_STEPS))
        set_kind(self.bar, reached=state.finished)
        box.addWidget(self.bar)

        self.next = ElidedLabel(next_text(state))
        self.next.setObjectName("small")
        box.addWidget(self.next)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Open the quest on a left click."""
        if event.button() == Qt.MouseButton.LeftButton:
            self._opened(self.state.quest.id)
            event.accept()
        else:
            super().mouseReleaseEvent(event)
