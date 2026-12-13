"""The Quest Tome's window (Qt): the ready-made quests, each with **Add**.

Adding one gives a quest of your own (change it as you like) and opens it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from numbergoup.design import SPACE_M, SPACE_S, SPACE_XL, SPACE_XS
from numbergoup.quest_tome import TomeQuest, tome
from numbergoup.ui_qt.style import set_kind, stylesheet
from numbergoup.ui_qt.widgets.tip import card
from numbergoup.wording.quest_board import TOME, TOME_HINT, plan_text

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import QuestBoardHost

TOME_WIDTH = 560
TOME_HEIGHT = 520


class TomeDialog(QDialog):
    """The Quest Tome: a row for each ready-made quest; :attr:`added` is the one added."""

    def __init__(self, host: QuestBoardHost) -> None:
        """Build the window."""
        super().__init__(host.dialog_parent())
        self.host = host
        self.added: int | None = None
        """The new quest's id, once one's added."""
        palette = host.colours
        self.setWindowTitle(TOME)
        self.setObjectName("page")
        self.setStyleSheet(
            stylesheet(palette) + f" QDialog#page {{ background: {palette.surface}; }}"
        )
        self.resize(TOME_WIDTH, TOME_HEIGHT)
        box = QVBoxLayout(self)
        box.setContentsMargins(SPACE_XL, SPACE_XL, SPACE_XL, SPACE_XL)
        box.setSpacing(SPACE_S)
        heading = QLabel(TOME.upper())
        heading.setObjectName("tiny")
        hint = QLabel(TOME_HINT)
        hint.setObjectName("small")
        hint.setWordWrap(True)
        box.addWidget(heading)
        box.addWidget(hint)
        rows = QWidget()
        rows.setObjectName("cardPage")  # see-through, as the window behind it is
        column = QVBoxLayout(rows)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(SPACE_S)
        self.add_buttons: dict[str, QPushButton] = {}
        for quest in tome():
            column.addWidget(self._row(quest))
        column.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(rows)
        scroll.viewport().setAutoFillBackground(False)
        box.addWidget(scroll, 1)
        close = QPushButton("Close")
        close.setToolTip("Close the Tome")
        set_kind(close, kind="secondary")
        close.clicked.connect(lambda _checked=False: self.reject())
        box.addWidget(close, 0, Qt.AlignmentFlag.AlignRight)

    def _row(self, quest: TomeQuest) -> QFrame:
        plan = quest.plan
        row = QFrame()
        row.setObjectName("questRow")
        line = QHBoxLayout(row)
        line.setContentsMargins(SPACE_M, SPACE_S, SPACE_M, SPACE_S)
        line.setSpacing(SPACE_S)
        words = QVBoxLayout()
        words.setSpacing(SPACE_XS)
        title = QLabel(plan.title)
        title.setObjectName("goalName")
        title.setTextFormat(Qt.TextFormat.PlainText)
        about = QLabel(f"{plan.summary}\n{plan_text(plan)}" if plan.summary else plan_text(plan))
        about.setObjectName("small")
        about.setWordWrap(True)
        about.setTextFormat(Qt.TextFormat.PlainText)
        words.addWidget(title)
        words.addWidget(about)
        line.addLayout(words, 1)
        add = QPushButton("Add")
        set_kind(add, kind="primary", size="small")
        add.clicked.connect(lambda _checked=False, key=quest.key: self.add(key))
        stages = tuple(stage.name for stage in plan.stages if stage.name)
        add.setToolTip(
            card(
                self.host.colours,
                plan.title,
                kind="From the Quest Tome",
                details=stages,
                hint="Adds it as a quest of your own, to change as you like.",
                flavour="Copied fair from the guild's own tome.",
            )
        )
        line.addWidget(add, 0, Qt.AlignmentFlag.AlignVCenter)
        self.add_buttons[quest.key] = add
        return row

    def add(self, key: str) -> None:
        """Add the Tome's quest ``key``, say so, and close."""
        state = self.host.call(self.host.book.quest_board.add_from_tome, key)
        if state is None:
            return
        self.added = state.quest.id
        self.host.say(f"Added the quest “{state.quest.title}” ({state.total} steps).")
        self.accept()
