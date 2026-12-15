"""A quest step's marks in its right-click menu (Qt): its milestone step, or critical.

Both the quest's page and the mini window's checklist offer them, as ticks in the
step's menu: **Milestone step** (locked until the rest of its milestone is done)
and **Critical** (done in order, after the steps above it).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu

from numbergoup.wording.quest_board import (
    CRITICAL_STEP,
    CRITICAL_STEP_HINT,
    MILESTONE_STEP,
    MILESTONE_STEP_HINT,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from numbergoup.domain.quest_board import Step
    from numbergoup.service.quest_board import QuestBoardService


def add_marks(
    menu: QMenu,
    board: QuestBoardService,
    call: Callable[..., object],
    step: Step,
) -> None:
    """Add ``step``'s marks to ``menu`` as ticks, each changed through ``call``."""
    menu.addSeparator()
    menu.setToolTipsVisible(True)
    for label, hint, milestone, critical, ticked in (
        (MILESTONE_STEP, MILESTONE_STEP_HINT, not step.milestone, step.critical, step.milestone),
        (CRITICAL_STEP, CRITICAL_STEP_HINT, step.milestone, not step.critical, step.critical),
    ):
        action = QAction(label, menu)
        action.setCheckable(True)
        action.setChecked(ticked)
        action.setToolTip(hint)
        action.triggered.connect(
            lambda _checked=False, m=milestone, c=critical: call(
                lambda: board.set_marks(step.id, milestone=m, critical=c)
            )
        )
        menu.addAction(action)
