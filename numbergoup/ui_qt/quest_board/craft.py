"""Quest Craft's window (Qt): the goal, its milestones and their steps, drafted by hand.

Opened from the Quest Board to craft a new quest, or from a quest's page to
reshape it (see :mod:`numbergoup.domain.quest_craft`). At the top are the goal and
what it's for; below, a card for each milestone (see
:mod:`~numbergoup.ui_qt.quest_board.craft_parts`) and **+ Milestone**. The draft is
checked as it changes: what's still needed shows above the buttons, and **Craft
it** (or **Save**) waits until there's nothing. Saving a reshaped quest that would
delete ticked steps asks first.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from numbergoup.design import SPACE_S, SPACE_XL
from numbergoup.domain.errors import UserError
from numbergoup.domain.quest_board import MAX_QUEST_TITLE, MAX_SUMMARY, QuestState
from numbergoup.domain.quest_craft import (
    Draft,
    DraftMilestone,
    DraftStep,
    checked,
    draft_of,
    losing,
    new_draft,
    plan_of_draft,
)
from numbergoup.ui_qt.quest_board.craft_parts import MilestoneCard
from numbergoup.ui_qt.style import set_kind, stylesheet
from numbergoup.ui_qt.widgets.tip import card
from numbergoup.wording.quest_board import CRAFT, CRAFT_HINT, RECRAFT_HINT, plan_text

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import QuestBoardHost

CRAFT_WIDTH = 600
CRAFT_HEIGHT = 640


class CraftDialog(QDialog):
    """Quest Craft, for a new quest or ``state``'s; :attr:`made` is the quest's id once saved."""

    def __init__(self, host: QuestBoardHost, state: QuestState | None = None) -> None:
        """Build the window from a fresh draft, or from ``state`` to reshape it."""
        super().__init__(host.dialog_parent())
        self.host = host
        self.state = state
        self._building = True
        """While the cards are made, each edit isn't checked (that's done once, after)."""
        self.made: int | None = None
        self.cards: list[MilestoneCard] = []
        self.loose: MilestoneCard | None = None
        draft = new_draft() if state is None else draft_of(state)
        palette = host.colours
        self.setWindowTitle(CRAFT if state is None else f"{CRAFT}: {state.quest.title}")
        self.setObjectName("page")
        self.setStyleSheet(
            stylesheet(palette) + f" QDialog#page {{ background: {palette.surface}; }}"
        )
        self.resize(CRAFT_WIDTH, CRAFT_HEIGHT)
        box = QVBoxLayout(self)
        box.setContentsMargins(SPACE_XL, SPACE_XL, SPACE_XL, SPACE_XL)
        box.setSpacing(SPACE_S)
        heading = QLabel(CRAFT.upper())
        heading.setObjectName("tiny")
        hint = QLabel(CRAFT_HINT if state is None else RECRAFT_HINT)
        hint.setObjectName("small")
        hint.setWordWrap(True)
        box.addWidget(heading)
        box.addWidget(hint)
        self.goal = self._line(
            draft.goal, "The goal, such as Open a bakery stall", MAX_QUEST_TITLE
        )
        self.goal.setToolTip(card(palette, "The goal", details=("It's the quest's name",)))
        self.summary = self._line(draft.summary, "What it's for (optional)", MAX_SUMMARY)
        self.summary.setToolTip(card(palette, "What it's for", details=("A line under its name",)))
        box.addWidget(self.goal)
        box.addWidget(self.summary)

        rows = QWidget()
        rows.setObjectName("cardPage")  # see-through, as the window behind it is
        self.column = QVBoxLayout(rows)
        self.column.setContentsMargins(0, 0, 0, 0)
        self.column.setSpacing(SPACE_S)
        self.column.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(rows)
        scroll.viewport().setAutoFillBackground(False)
        self.scroller = scroll
        box.addWidget(scroll, 1)
        self.add_button = QPushButton("+ Milestone")
        set_kind(self.add_button, kind="secondary", size="small")
        self.add_button.setToolTip(
            card(palette, "Add a milestone", details=("It goes last; name it, then its steps",))
        )
        self.add_button.clicked.connect(lambda _checked=False: self.add_milestone(focus=True))
        box.addWidget(self.add_button, 0, Qt.AlignmentFlag.AlignLeft)

        self.problem = QLabel("")
        self.problem.setObjectName("small")
        self.problem.setWordWrap(True)
        self.problem.setTextFormat(Qt.TextFormat.PlainText)
        box.addWidget(self.problem)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.setToolTip("Close, keeping nothing of the draft")
        set_kind(cancel, kind="secondary")
        cancel.clicked.connect(lambda _checked=False: self.reject())
        self.save_button = QPushButton("⚒ Craft it" if state is None else "Save")
        set_kind(self.save_button, kind="primary")
        self.save_button.setToolTip(
            card(
                palette,
                "Craft it" if state is None else "Save",
                hint="Adds the quest and opens it." if state is None else "Reshapes the quest.",
                flavour="Measure twice, cut once.",
            )
        )
        self.save_button.clicked.connect(lambda _checked=False: self.save())
        buttons.addWidget(cancel)
        buttons.addWidget(self.save_button)
        box.addLayout(buttons)

        if draft.loose:
            self.loose = self._card(DraftMilestone(steps=draft.loose), loose=True)
        for milestone in draft.milestones:
            self.add_milestone(milestone)
        self._building = False
        self.check()
        self.goal.setFocus()

    def _line(self, text: str, placeholder: str, limit: int) -> QLineEdit:
        field = QLineEdit(text)
        field.setPlaceholderText(placeholder)
        field.setMaxLength(limit)
        field.textChanged.connect(lambda _text: self.check())
        return field

    # ----- milestones -----

    def _card(self, milestone: DraftMilestone, *, loose: bool = False) -> MilestoneCard:
        made = MilestoneCard(
            self.host.colours,
            milestone,
            changed=self.check,
            remove=self.remove_milestone,
            today=self.host.book.today(),
            loose=loose,
        )
        self.column.insertWidget(self.column.count() - 1, made)  # before the stretch
        return made

    def add_milestone(
        self, milestone: DraftMilestone | None = None, *, focus: bool = False
    ) -> MilestoneCard:
        """Add a card for ``milestone`` at the end (a new one, with a line for a step)."""
        made = self._card(milestone or DraftMilestone(steps=[DraftStep()]))
        self.cards.append(made)
        if focus:
            made.name.setFocus()
            self.scroller.ensureWidgetVisible(made)
        self.check()
        return made

    def remove_milestone(self, milestone: MilestoneCard) -> None:
        """Take ``milestone``'s card, and its steps, out of the draft."""
        self.cards.remove(milestone)
        milestone.setParent(None)
        milestone.deleteLater()
        self.check()

    # ----- the draft -----

    def draft(self) -> Draft:
        """Return the quest as drafted."""
        return Draft(
            self.goal.text(),
            self.summary.text(),
            [milestone.draft() for milestone in self.cards],
            [] if self.loose is None else self.loose.draft().steps,
        )

    def check(self) -> None:
        """Say what the draft still needs, or its size; **Craft it** waits until it's whole."""
        if self._building:
            return
        try:
            tidy = checked(self.draft())
        except UserError as error:
            self.problem.setText(str(error))
            self.save_button.setEnabled(False)
            return
        self.problem.setText(f"{tidy.goal}: {plan_text(plan_of_draft(tidy))}")
        self.save_button.setEnabled(True)

    def save(self) -> None:
        """Craft or reshape the quest, say so, and close; keep the window open if it can't be."""
        board = self.host.book.quest_board
        draft = self.draft()
        if self.state is None:
            state = self.host.call(board.craft, draft)
        else:
            if (gone := losing(self.state, draft)) and not self._confirm(len(gone)):
                return
            state = self.host.call(board.recraft, self.state.quest.id, draft)
        if state is None:
            return
        self.made = state.quest.id
        verb = "Crafted" if self.state is None else "Reshaped"
        self.host.say(f"{verb} the quest “{state.quest.title}” ({state.total} steps).")
        self.accept()

    def _confirm(self, ticked: int) -> bool:
        steps = "a ticked step" if ticked == 1 else f"{ticked} ticked steps"
        answer = QMessageBox.question(
            self, "Remove ticked steps",
            f"This removes {steps}, and the XP {'it' if ticked == 1 else 'they'} earned.",
        )  # fmt: skip
        return answer == QMessageBox.StandardButton.Yes
