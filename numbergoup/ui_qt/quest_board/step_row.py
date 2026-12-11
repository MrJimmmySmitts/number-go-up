"""A step on a quest's page (Qt): a box to tick it off, its title, and its details.

Ticking the box calls the page's ``toggle``; a right-click offers changing or
deleting the step. Details are shown as plain text: a guide's links are kept as
words, never opened from here.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QCheckBox, QFrame, QHBoxLayout, QLabel, QVBoxLayout
from sketchkit.palette import Palette

from numbergoup.design import SPACE_S, SPACE_XS
from numbergoup.domain.quest_board import STEP_XP, Step
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.widgets.tip import card


class StepRow(QFrame):
    """One step: a tick box, its title (struck through once done) and its details."""

    def __init__(
        self,
        step: Step,
        toggle: Callable[[StepRow, bool], None],
        menu: Callable[[QPoint, Step], None],
        palette: Palette,
    ) -> None:
        """Show ``step`` in ``palette``; ticking calls ``toggle`` and a right-click ``menu``."""
        super().__init__()
        self.step = step
        self.setObjectName("questStep")
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(lambda at: menu(self.mapToGlobal(at), step))
        self.setToolTip(
            card(
                palette, step.title, kind="Quest step", hint="Right-click to change or delete it."
            )
        )
        row = QHBoxLayout(self)
        row.setContentsMargins(SPACE_S, SPACE_S, SPACE_S, SPACE_S)
        row.setSpacing(SPACE_S)
        self.box = QCheckBox()
        self.box.setChecked(step.done is not None)
        self.box.setToolTip(
            card(palette, f"Done {step.done:%d %b %Y}", hint="Untick it to undo.")
            if step.done
            else card(palette, "Tick it off", effects=(f"+{STEP_XP} XP",))
        )
        self.box.clicked.connect(lambda checked: toggle(self, bool(checked)))
        row.addWidget(self.box, 0, Qt.AlignmentFlag.AlignTop)

        words = QVBoxLayout()
        words.setSpacing(SPACE_XS)
        self.title = QLabel(step.title)
        self.title.setObjectName("stepTitle")
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        self.title.setWordWrap(True)
        set_kind(self.title, done=step.done is not None)
        words.addWidget(self.title)
        self.details = QLabel(step.details)
        self.details.setObjectName("small")
        self.details.setTextFormat(Qt.TextFormat.PlainText)
        self.details.setWordWrap(True)
        self.details.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.details.setVisible(bool(step.details))
        words.addWidget(self.details)
        row.addLayout(words, 1)
