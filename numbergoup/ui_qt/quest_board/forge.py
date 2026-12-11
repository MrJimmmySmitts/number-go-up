"""The Quest Forge's window (Qt): five questions, a preview of the plan, and **Forge it**.

What's typed and picked is made into a plan as it changes (see
:mod:`numbergoup.domain.quest_forge`), shown below the questions; **Forge it**
adds it as a quest of your own and opens it.
"""

from __future__ import annotations

from datetime import date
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
from numbergoup.domain.errors import UserError
from numbergoup.domain.quest_board import MAX_QUEST_TITLE
from numbergoup.domain.quest_forge import Answers, Kind, Pace, Start
from numbergoup.ui_qt.style import set_kind, stylesheet
from numbergoup.ui_qt.widgets.date_picker import DatePicker
from numbergoup.ui_qt.widgets.tip import card
from numbergoup.wording.quest_board import FORGE, FORGE_HINT, plan_outline

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import QuestBoardHost

FORGE_WIDTH = 560
PREVIEW_HEIGHT = 220


class ForgeDialog(QDialog):
    """The Quest Forge; :attr:`made` is the new quest's id once it's forged."""

    def __init__(self, host: QuestBoardHost) -> None:
        """Build the window, asking the five questions."""
        super().__init__(host.dialog_parent())
        self.host = host
        self.made: int | None = None
        self.by: date | None = None
        palette = host.colours
        self.setWindowTitle(FORGE)
        self.setObjectName("page")
        self.setStyleSheet(
            stylesheet(palette) + f" QDialog#page {{ background: {palette.surface}; }}"
        )
        self.setMinimumWidth(FORGE_WIDTH)
        box = QVBoxLayout(self)
        box.setContentsMargins(SPACE_XL, SPACE_XL, SPACE_XL, SPACE_XL)
        box.setSpacing(SPACE_S)
        heading = QLabel(FORGE.upper())
        heading.setObjectName("tiny")
        hint = QLabel(FORGE_HINT)
        hint.setObjectName("small")
        hint.setWordWrap(True)
        box.addWidget(heading)
        box.addWidget(hint)

        self.goal = QLineEdit()
        self.goal.setPlaceholderText("1. What's the goal? Such as Open a bakery stall")
        self.goal.setMaxLength(MAX_QUEST_TITLE)
        self.goal.setToolTip(card(palette, "The goal", details=("It becomes the quest's name",)))
        box.addWidget(self.goal)
        self.kind = self._choice(
            [f"{kind.label}: {kind.covers}" for kind in Kind], "2. What kind of goal is it?"
        )
        box.addWidget(self.kind)
        when = QHBoxLayout()
        when.setSpacing(SPACE_S)
        self.day_button = QPushButton("")
        set_kind(self.day_button, kind="picker")
        self.day_button.setToolTip(
            card(
                palette,
                "3. By when?",
                details=("The stages get days spread evenly to it",),
                hint="Leave it, and they're paced by the hours you have.",
            )
        )
        self.day_button.clicked.connect(lambda _checked=False: self.pick_day())
        self.clear_button = QPushButton("No day")
        set_kind(self.clear_button, kind="link")
        self.clear_button.setToolTip(card(palette, "No day", hint="Pace it by the hours instead."))
        self.clear_button.clicked.connect(lambda _checked=False: self.set_by(None))
        when.addWidget(self.day_button, 1)
        when.addWidget(self.clear_button)
        box.addLayout(when)
        self.start = self._choice([start.label for start in Start], "4. How far along is it?")
        box.addWidget(self.start)
        self.pace = self._choice([pace.label for pace in Pace], "5. How much time a week?")
        self.pace.setCurrentIndex(list(Pace).index(Pace.STEADY))
        box.addWidget(self.pace)

        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setFixedHeight(PREVIEW_HEIGHT)
        self.preview.setToolTip(
            card(palette, "The plan", details=("Change any of it once it's forged",))
        )
        box.addWidget(self.preview)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.setToolTip("Close without forging")
        set_kind(cancel, kind="secondary")
        cancel.clicked.connect(lambda _checked=False: self.reject())
        self.forge_button = QPushButton("⚒ Forge it")
        set_kind(self.forge_button, kind="primary")
        self.forge_button.setDefault(True)
        self.forge_button.setToolTip(
            card(palette, "Forge it", hint="Adds the quest and opens it.", flavour="Strike now.")
        )
        self.forge_button.clicked.connect(lambda _checked=False: self.save())
        buttons.addWidget(cancel)
        buttons.addWidget(self.forge_button)
        box.addLayout(buttons)
        self.goal.textChanged.connect(lambda _text: self.show_plan())
        for picker in (self.kind, self.start, self.pace):
            picker.currentIndexChanged.connect(lambda _index: self.show_plan())
        self.set_by(None)
        self.goal.setFocus()

    def _choice(self, items: list[str], tip: str) -> QComboBox:
        picker = QComboBox()
        picker.addItems(items)
        picker.setToolTip(card(self.host.colours, tip))
        return picker

    def answers(self) -> Answers:
        """Return what's been answered so far."""
        return Answers(
            self.goal.text(),
            list(Kind)[self.kind.currentIndex()],
            list(Start)[self.start.currentIndex()],
            list(Pace)[self.pace.currentIndex()],
            self.by,
        )

    def set_by(self, day: date | None) -> None:
        """Set (or clear, with ``None``) the day the goal is for."""
        self.by = day
        self.day_button.setText(f"3. By {day:%d %B %Y}  ▾" if day else "3. By when? (optional)  ▾")
        self.clear_button.setVisible(day is not None)
        self.show_plan()

    def pick_day(self) -> None:
        """Ask for the day on a calendar."""
        picker = DatePicker(
            self, self.host.colours, selected=self.by, today=self.host.book.today(), title="BY"
        )
        picked = picker.ask(self.day_button.mapToGlobal(self.day_button.rect().bottomLeft()))
        if picked is not None:
            self.set_by(picked)

    def show_plan(self) -> None:
        """Show the plan the answers make, or what's still needed."""
        try:
            plan = self.host.book.quest_board.preview(self.answers())
        except UserError as error:
            self.preview.setPlainText(str(error))
            self.forge_button.setEnabled(False)
            return
        self.preview.setPlainText(plan_outline(plan))
        self.forge_button.setEnabled(True)

    def save(self) -> None:
        """Forge the quest, say so, and close; keep the window open if it can't be."""
        state = self.host.call(self.host.book.quest_board.forge, self.answers())
        if state is None:
            return
        self.made = state.quest.id
        self.host.say(f"Forged the quest “{state.quest.title}” ({state.total} steps).")
        self.accept()
