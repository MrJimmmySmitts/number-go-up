"""Quest Craft's pieces (Qt): a card for each milestone, with a line for each step.

A :class:`MilestoneCard` has the milestone's name, a day to reach it by, its
steps, **+ Step** and a button to remove it; the steps before a quest's first
milestone get a card with no name (``loose``). Each :class:`StepLine` is a field
and a button to remove it; Enter in a card's last line adds the next. A ticked
step is marked, so it's plain which removals take XP with them. Each change calls
``changed``, so the window can check the draft as it goes.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from sketchkit.palette import Palette

from numbergoup.design import SPACE_M, SPACE_S, SPACE_XS
from numbergoup.domain.quest_board import MAX_STAGE, MAX_STEP_TITLE, STAGE_BONUS, STEP_XP
from numbergoup.domain.quest_craft import DraftMilestone, DraftStep
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.widgets.date_picker import DatePicker
from numbergoup.ui_qt.widgets.tip import card
from numbergoup.wording.quest_board import MILESTONE, NEW_STAGE


class StepLine(QWidget):
    """One step's field, and a button to remove it."""

    def __init__(self, owner: MilestoneCard, step: DraftStep) -> None:
        """Show ``step`` in ``owner``'s list."""
        super().__init__()
        self.step = step
        palette = owner.colours
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(SPACE_S)
        self.mark = QLabel("✓" if step.done else "•")
        self.mark.setObjectName("small")
        self.mark.setToolTip(
            card(palette, "Done", hint="Removing it takes its XP with it.")
            if step.done
            else card(palette, "A step", effects=(f"+{STEP_XP} XP when it's ticked",))
        )
        row.addWidget(self.mark)
        self.field = QLineEdit(step.title)
        self.field.setPlaceholderText("A step, such as Call the council")
        self.field.setMaxLength(MAX_STEP_TITLE)
        self.field.setToolTip(card(palette, "The step", hint="Enter adds the next one."))
        self.field.textChanged.connect(lambda _text: owner.changed())
        self.field.returnPressed.connect(lambda: owner.entered(self))
        row.addWidget(self.field, 1)
        self.remove = QPushButton("✕")
        set_kind(self.remove, kind="link", size="small")
        self.remove.setToolTip(
            card(palette, "Remove the step", hint="Its XP goes too." if step.done else "")
        )
        self.remove.clicked.connect(lambda _checked=False: owner.remove_step(self))
        row.addWidget(self.remove)

    def draft(self) -> DraftStep:
        """Return the step as typed."""
        return DraftStep(self.field.text(), self.step.id, self.step.done)


class MilestoneCard(QFrame):
    """One milestone: its name, its day, its steps and **+ Step** (no name if ``loose``)."""

    def __init__(
        self,
        palette: Palette,
        milestone: DraftMilestone,
        *,
        changed: Callable[[], None],
        remove: Callable[[MilestoneCard], None],
        today: date,
        loose: bool = False,
    ) -> None:
        """Show ``milestone``; ``remove`` takes the card away, ``changed`` hears each edit."""
        super().__init__()
        self.colours = palette
        self.milestone = milestone
        self.changed = changed
        self.loose = loose
        self.today = today
        self.due = milestone.due
        self.lines: list[StepLine] = []
        self.setObjectName("questRow")
        box = QVBoxLayout(self)
        box.setContentsMargins(SPACE_M, SPACE_S, SPACE_M, SPACE_S)
        box.setSpacing(SPACE_XS)
        top = QHBoxLayout()
        top.setSpacing(SPACE_S)
        self.name = QLineEdit(milestone.name)
        self.name.setPlaceholderText("The milestone, such as Find the trailer")
        self.name.setMaxLength(MAX_STAGE)
        self.name.setToolTip(
            card(
                palette,
                MILESTONE,
                details=("A checkpoint on the way: the next opens once its steps are done",),
                effects=(f"+{STAGE_BONUS} XP when it's reached",),
            )
        )
        self.name.textChanged.connect(lambda _text: changed())
        self.heading = QLabel(NEW_STAGE.upper())
        self.heading.setObjectName("tiny")
        self.heading.setToolTip(
            card(palette, NEW_STAGE, details=("Steps before the first milestone",))
        )
        self.day_button = QPushButton("")
        set_kind(self.day_button, kind="picker", size="small")
        self.day_button.setToolTip(
            card(palette, "Reach it by", details=("Optional: it shows on the Calendar",))
        )
        self.day_button.clicked.connect(lambda _checked=False: self.pick_day())
        self.clear_day = QPushButton("No day")
        set_kind(self.clear_day, kind="link", size="small")
        self.clear_day.setToolTip(card(palette, "No day", hint="Clears the day."))
        self.clear_day.clicked.connect(lambda _checked=False: self.set_due(None))
        self.drop = QPushButton("Remove")
        set_kind(self.drop, kind="link", size="small")
        self.drop.setToolTip(
            card(palette, "Remove the milestone", hint="Its steps, and their XP, go too.")
        )
        self.drop.clicked.connect(lambda _checked=False: remove(self))
        for widget, stretch in ((self.heading, 1), (self.name, 1), (self.day_button, 0)):
            top.addWidget(widget, stretch)
        top.addWidget(self.clear_day)
        top.addWidget(self.drop)
        box.addLayout(top)
        self.heading.setVisible(loose)
        self.name.setVisible(not loose)
        self.day_button.setVisible(not loose)
        self.drop.setVisible(not loose)
        self.steps_box = QVBoxLayout()
        self.steps_box.setSpacing(SPACE_XS)
        box.addLayout(self.steps_box)
        self.add_button = QPushButton("+ Step")
        set_kind(self.add_button, kind="link", size="small")
        self.add_button.setToolTip(card(palette, "Add a step", hint="Or press Enter in the last."))
        self.add_button.clicked.connect(lambda _checked=False: self.add_step().field.setFocus())
        box.addWidget(self.add_button, 0, Qt.AlignmentFlag.AlignLeft)
        self.add_button.setVisible(not loose)
        for step in milestone.steps:
            self.add_step(step)
        self.set_due(self.due)

    # ----- steps -----

    def add_step(self, step: DraftStep | None = None, after: StepLine | None = None) -> StepLine:
        """Add a line for ``step`` (an empty one if ``None``), after ``after`` or at the end."""
        line = StepLine(self, step or DraftStep())
        at = len(self.lines) if after is None else self.lines.index(after) + 1
        self.lines.insert(at, line)
        self.steps_box.insertWidget(at, line)
        self.changed()
        return line

    def remove_step(self, line: StepLine) -> None:
        """Take ``line``'s step out."""
        self.lines.remove(line)
        line.setParent(None)
        line.deleteLater()
        self.changed()

    def entered(self, line: StepLine) -> None:
        """Enter in a step: add the next one after it, or go to the one there."""
        if self.loose:
            return
        at = self.lines.index(line)
        if at + 1 < len(self.lines) and not self.lines[at + 1].field.text():
            self.lines[at + 1].field.setFocus()
        else:
            self.add_step(after=line).field.setFocus()

    # ----- its day -----

    def set_due(self, day: date | None) -> None:
        """Set (or clear, with ``None``) the day to reach it by."""
        self.due = day
        self.day_button.setText(f"By {day:%d %b %Y}  ▾" if day else "By when?  ▾")
        self.clear_day.setVisible(day is not None and not self.loose)
        self.changed()

    def pick_day(self) -> None:
        """Ask for the day on a calendar."""
        picker = DatePicker(self, self.colours, selected=self.due, today=self.today, title="BY")
        picked = picker.ask(self.day_button.mapToGlobal(self.day_button.rect().bottomLeft()))
        if picked is not None:
            self.set_due(picked)

    def draft(self) -> DraftMilestone:
        """Return the milestone as typed."""
        steps = [line.draft() for line in self.lines]
        return DraftMilestone(self.name.text(), steps, self.due, self.milestone.track)
