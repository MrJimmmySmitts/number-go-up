"""The window for adding your own task to the catalogue (Qt)."""

from __future__ import annotations

import functools
from typing import TYPE_CHECKING

from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QVBoxLayout,
)
from sketchkit.palette import Palette

from numbergoup.catalogue import guess_category
from numbergoup.design import CORNER_S, SMALLEST_TEXT, SPACE_S, SPACE_XL, SPACE_XS
from numbergoup.domain.categories import Category
from numbergoup.domain.dated import describe_dated, is_dated
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.schedule import EVERY_DAY, WEEKDAY_NAMES, describe_schedule
from numbergoup.domain.skills import DEFAULT_SKILL, Skill, ordered_skills, suggest_skills
from numbergoup.palette import rarity_colour, stat_colour, tint
from numbergoup.ui_qt.style import set_kind, stylesheet
from numbergoup.ui_qt.widgets.icons import dot_icon
from numbergoup.ui_qt.widgets.tip import item
from numbergoup.ui_qt.windows.dated_picker import pick_dated
from numbergoup.wording.item_cards import STAT_FLAVOUR, ItemCard

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import DialogHost


def toggle_style(on: bool, colour: str, palette: Palette) -> str:
    """Return the style for a small on/off button in ``colour``."""
    if on:
        return (
            f"QPushButton {{ background: {tint(colour, palette)}; color: {colour};"
            f" border: 1px solid {colour}; border-radius: {CORNER_S}px; padding: 4px 8px;"
            f" font-size: {SMALLEST_TEXT}px; font-weight: 700; }}"
        )
    return (
        f"QPushButton {{ background: {palette.surface}; color: {palette.muted};"
        f" border: 1px solid {palette.border}; border-radius: {CORNER_S}px; padding: 4px 8px;"
        f" font-size: {SMALLEST_TEXT}px; font-weight: 700; }}"
        f" QPushButton:hover {{ background: {palette.hover}; }}"
    )


class NewTaskDialog(QDialog):
    """A small window for adding your own task: title, category, rarity, stats, schedule."""

    def __init__(
        self, host: DialogHost, title: str = "", category: Category | None = None
    ) -> None:
        """Build the dialog, pre-filled with ``title`` and ``category`` if given."""
        super().__init__(host.dialog_parent())
        self.host = host
        palette = host.colours
        self.setWindowTitle("New task")
        self.setObjectName("page")
        self.setStyleSheet(
            stylesheet(palette) + f" QDialog#page {{ background: {palette.surface}; }}"
        )
        self.rarity = Rarity.COMMON
        self._category = category
        self.weekdays = 0
        self.dated = (0, 0)  # (month_day, month): monthly or yearly instead of weekdays
        self._skills: tuple[Skill, ...] | None = None  # None: guessed from the title

        box = QVBoxLayout(self)
        box.setContentsMargins(SPACE_XL, SPACE_XL, SPACE_XL, SPACE_XL)
        box.setSpacing(SPACE_S)
        box.addWidget(self._named(QLabel("NEW TASK"), "tiny"))
        self.title_box = QLineEdit(title)
        self.title_box.setToolTip("What the task is; its stats are guessed from the words")
        self.title_box.setPlaceholderText("What's the task?")
        self.title_box.setMinimumWidth(380)
        self.title_box.textEdited.connect(lambda _text: self._paint())
        self.title_box.returnPressed.connect(self.add)
        box.addWidget(self.title_box)

        pickers = QHBoxLayout()
        pickers.setSpacing(SPACE_S)
        self._category_button = self._button("", self._choose_category, "picker")
        self._category_button.setToolTip("The task's category")
        pickers.addWidget(self._category_button)
        self._rarity_button = self._button("", self._choose_rarity, "picker")
        self._rarity_button.setToolTip("How rare it is: rarer tasks earn more XP")
        pickers.addWidget(self._rarity_button)
        pickers.addStretch(1)
        box.addLayout(pickers)

        stats = QHBoxLayout()
        stats.setSpacing(SPACE_XS)
        stats.addWidget(self._named(QLabel("Trains"), "small"))
        stats.addSpacing(4)
        self._stat_buttons: dict[Skill, QPushButton] = {}
        for skill in Skill:
            button = QPushButton(skill.label)
            button.setToolTip(
                item(
                    palette,
                    ItemCard(
                        skill.label,
                        skill,
                        "Stat",
                        (f"Trained by {skill.blurb}",),
                        flavour=STAT_FLAVOUR[skill],
                    ),
                )
            )
            button.clicked.connect(functools.partial(self.toggle_skill, skill))
            stats.addWidget(button)
            self._stat_buttons[skill] = button
        stats.addStretch(1)
        box.addLayout(stats)

        days = QHBoxLayout()
        days.setSpacing(SPACE_XS)
        days.addWidget(self._named(QLabel("Repeats"), "small"))
        days.addSpacing(4)
        self._day_buttons: dict[int, QPushButton] = {}
        for index, name in enumerate(WEEKDAY_NAMES):
            button = QPushButton(name)
            button.setToolTip(f"Repeats on {name}")
            button.clicked.connect(functools.partial(self.toggle_day, 1 << index))
            days.addWidget(button)
            self._day_buttons[1 << index] = button
        days.addSpacing(SPACE_S)
        self._every_day = QPushButton("Every day")
        self._every_day.setToolTip("A daily task: on the board every day")
        self._every_day.clicked.connect(lambda _checked=False: self.toggle_every_day())
        days.addWidget(self._every_day)
        self._monthly = QPushButton("Monthly…")
        self._monthly.setToolTip("Due once a month, on a day you pick")
        self._monthly.clicked.connect(lambda _checked=False: self.choose_dated(yearly=False))
        days.addWidget(self._monthly)
        self._yearly = QPushButton("Yearly…")
        self._yearly.setToolTip("Due once a year, on a date you pick")
        self._yearly.clicked.connect(lambda _checked=False: self.choose_dated(yearly=True))
        days.addWidget(self._yearly)
        days.addStretch(1)
        box.addLayout(days)
        self._schedule_note = self._named(QLabel(""), "faint")
        box.addWidget(self._schedule_note)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = self._button("Cancel", self.reject, "ghost")
        cancel.setToolTip("Close without adding it")
        buttons.addWidget(cancel)
        add = self._button("Add task", self.add, "primary")
        add.setToolTip("Add the task to the board")
        add.setDefault(True)
        buttons.addWidget(add)
        box.addSpacing(4)
        box.addLayout(buttons)
        self._paint()
        self.title_box.setFocus()

    @staticmethod
    def _named(widget: QLabel, name: str) -> QLabel:
        widget.setObjectName(name)
        return widget

    def _button(self, text: str, command: object, kind: str) -> QPushButton:
        button = QPushButton(text)
        set_kind(button, kind=kind)
        button.setAutoDefault(False)
        button.clicked.connect(lambda _checked=False: command())  # type: ignore[operator]
        return button

    # ----- state -----

    def category(self) -> Category:
        """Return the chosen category, or the one guessed from the title."""
        return self._category or guess_category(self.title_box.text())

    def skills(self) -> tuple[Skill, ...]:
        """Return the chosen stats, or the ones guessed from the title."""
        if self._skills is not None:
            return self._skills
        return suggest_skills(self.title_box.text()) or (DEFAULT_SKILL,)

    def toggle_skill(self, skill: Skill, _checked: bool = False) -> None:
        """Turn a stat on or off (the last one stays on)."""
        chosen = set(self.skills()) ^ {skill}
        if chosen:
            self._skills = ordered_skills(chosen)
        self._paint()

    def toggle_day(self, bit: int, _checked: bool = False) -> None:
        """Turn a weekday on or off (not monthly or yearly, then)."""
        if self.weekdays == EVERY_DAY:
            self.weekdays = 0
        self.weekdays ^= bit
        self.dated = (0, 0)
        self._paint()

    def toggle_every_day(self) -> None:
        """Make the task daily, or not."""
        self.weekdays = 0 if self.weekdays == EVERY_DAY else EVERY_DAY
        self.dated = (0, 0)
        self._paint()

    def choose_dated(self, *, yearly: bool) -> None:
        """Ask for a monthly day or yearly date; if it's already that kind, turn it off."""
        if is_dated(*self.dated) and bool(self.dated[1]) == yearly:
            self.set_dated((0, 0))
            return
        chosen = pick_dated(self, self.host.colours, yearly=yearly)
        if chosen is not None:
            self.set_dated(chosen)

    def set_dated(self, dated: tuple[int, int]) -> None:
        """Make the task monthly or yearly, ``(month_day, month)``; ``(0, 0)`` for neither."""
        self.dated = dated
        if is_dated(*dated):
            self.weekdays = 0
        self._paint()

    def schedule_note(self) -> str:
        """Return the line explaining the schedule."""
        return self._schedule_note.text()

    def _paint(self) -> None:
        palette = self.host.colours
        colour = rarity_colour(self.rarity, palette)
        self._rarity_button.setText(f"{self.rarity.label}  ▾")
        self._rarity_button.setIcon(dot_icon(colour))
        self._category_button.setText(f"{self.category().label}  ▾")
        chosen_skills = self.skills()
        for skill, button in self._stat_buttons.items():
            button.setStyleSheet(
                toggle_style(skill in chosen_skills, stat_colour(skill, palette), palette)
            )
        for bit, button in self._day_buttons.items():
            chosen = bool(self.weekdays & bit) and self.weekdays != EVERY_DAY
            button.setStyleSheet(toggle_style(chosen, palette.primary, palette))
        self._every_day.setStyleSheet(
            toggle_style(self.weekdays == EVERY_DAY, palette.primary, palette)
        )
        month_day, month = self.dated
        dated = is_dated(month_day, month)
        self._monthly.setStyleSheet(toggle_style(dated and not month, palette.primary, palette))
        self._yearly.setStyleSheet(toggle_style(dated and bool(month), palette.primary, palette))
        if dated:
            note = f"{describe_dated(month_day, month)}: in its own list, and due that day."
        elif self.weekdays == 0:
            note = "Not scheduled: it shows in Daily tasks."
        elif self.weekdays == EVERY_DAY:
            note = "Every day: always shown first in Daily tasks."
        else:
            note = f"Weekly duty on {describe_schedule(self.weekdays)}."
        self._schedule_note.setText(note)

    def _choose_category(self) -> None:
        menu = QMenu(self)
        current = self.category()
        for category in Category:
            action = QAction(category.label, menu)
            action.setCheckable(True)
            action.setChecked(category is current)
            action.triggered.connect(functools.partial(self.set_category, category))
            menu.addAction(action)
        menu.exec(self._category_button.mapToGlobal(self._category_button.rect().bottomLeft()))

    def set_category(self, category: Category, _checked: bool = False) -> None:
        """Choose the category."""
        self._category = category
        self._paint()

    def _choose_rarity(self) -> None:
        palette = self.host.colours
        menu = QMenu(self)
        for rarity in Rarity:
            action = QAction(
                dot_icon(rarity_colour(rarity, palette)),
                f"{rarity.label}  (+{rarity.xp} XP)",
                menu,
            )
            action.setCheckable(True)
            action.setChecked(rarity is self.rarity)
            action.triggered.connect(functools.partial(self.set_rarity, rarity))
            menu.addAction(action)
        menu.exec(self._rarity_button.mapToGlobal(self._rarity_button.rect().bottomLeft()))

    def set_rarity(self, rarity: Rarity, _checked: bool = False) -> None:
        """Choose the rarity."""
        self.rarity = rarity
        self._paint()

    def add(self) -> None:
        """Add the task, and close if that worked."""
        book = self.host.book
        task = self.host.call(
            functools.partial(book.tasks.add, dated=self.dated),
            self.title_box.text(),
            self.rarity,
            self.skills(),
            self.category(),
            self.weekdays,
        )
        if task is not None:
            self.host.say(f"Added “{task.title}” to {task.category.label}.")
            self.accept()
