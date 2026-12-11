"""A titled gallery of task cards (Qt): daily tasks (with search and filters) or weekly duties.

The daily one shows the Main Quest's next step above its cards.
"""

from __future__ import annotations

import contextlib
import functools
from typing import TYPE_CHECKING

from PySide6.QtCore import QTimer
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from numbergoup.design import SPACE_L, SPACE_M, SPACE_S, SPACE_XL, roles
from numbergoup.domain.categories import Category
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.schedule import WEEKDAY_NAMES
from numbergoup.palette import rarity_colour
from numbergoup.ui_qt.gallery.card_grid import CardGrid
from numbergoup.ui_qt.gallery.main_quest import MainQuestStrip
from numbergoup.ui_qt.gallery.task_card import CARD_HEIGHT, LEAST_WIDTH, MOST_WIDTH, TaskCard
from numbergoup.ui_qt.start_fresh import start_fresh
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.widgets.banner import with_banner
from numbergoup.ui_qt.widgets.icons import dot_icon

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import BoardHost

ALL_DONE_DAILY = "All done for today!\nThey'll be back tomorrow. Records lists what you did."
ALL_DONE_DUTIES = "All caught up on this week's duties.\nEach comes back on its next due day."
NO_DUTIES = "No weekly duties yet.\nRight-click any task  ›  Schedule to give it a day."
NO_DAILY = "No daily tasks yet.\nThe Add tasks panel's routine survey helps you pick some."
SEARCH_DELAY_MS = 220
SEARCH_LIMIT = 60


class GalleryBoard(QFrame):
    """A titled carousel of task cards, a page at a time: daily tasks or weekly duties."""

    DAILY = "daily"

    def __init__(self, host: BoardHost, kind: str, parent: QWidget | None = None) -> None:
        """Build the board; call :meth:`refresh` after tasks change."""
        super().__init__(parent)
        self.host = host
        self.book = host.book
        self.kind = kind
        self.setObjectName("card")
        self._category: Category | None = None
        self._rarity: Rarity | None = None
        self._search: QLineEdit | None = None
        stored = self.book.setting(f"{kind}.filters", {})
        if isinstance(stored, dict):
            with contextlib.suppress(ValueError):
                self._category = Category(stored["category"]) if stored.get("category") else None
                self._rarity = Rarity(stored["rarity"]) if stored.get("rarity") else None

        self.gallery = CardGrid(
            least_width=LEAST_WIDTH, most_width=MOST_WIDTH, card_height=CARD_HEIGHT
        )
        box = QVBoxLayout()
        box.setContentsMargins(SPACE_XL, SPACE_L, SPACE_XL, SPACE_L)
        box.setSpacing(SPACE_M)
        top = with_banner(self, box)
        top.setSpacing(8)
        self._top = top
        heading = QLabel("Daily tasks" if kind == self.DAILY else "Weekly duties")
        heading.setObjectName("heading")
        top.addWidget(heading)
        self._heading = heading
        self._subtitle = QLabel("")
        self._subtitle.setObjectName("small")
        top.addWidget(self._subtitle)
        top.addStretch(1)
        if kind == self.DAILY:
            add = self._button("＋ New", self._new_task, "secondary")
            add.setToolTip("Add a task of your own")
            set_kind(add, size="small")
            top.addWidget(add)
            self.more = self._button("⟲ Start fresh", self._more_menu, "secondary")
            self.more.setToolTip(
                "Clear every task and start again with the survey (it asks first)"
            )
            set_kind(self.more, size="small")
            top.addWidget(self.more)
        self._filters: QWidget | None = None
        self.main_quest: MainQuestStrip | None = None
        if kind == self.DAILY:
            self.main_quest = MainQuestStrip(host)
            box.addWidget(self.main_quest)
            self._filters = QWidget()
            self._filters.setLayout(self._build_filters())
            box.addWidget(self._filters)
        box.addWidget(self.gallery, 1)
        self._search_timer = QTimer(self)  # owned by the board: never fires after it's gone
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(SEARCH_DELAY_MS)
        self._search_timer.timeout.connect(self._search_now)
        self.refresh()

    def _button(self, text: str, command: object, kind: str) -> QPushButton:
        button = QPushButton(text)
        set_kind(button, kind=kind)
        button.clicked.connect(lambda _checked=False: command())  # type: ignore[operator]
        return button

    def _build_filters(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(SPACE_S)
        search = QLineEdit()
        search.setToolTip("Search every task, daily or not; Enter searches at once")
        search.setPlaceholderText(f"Search {self.book.tasks.catalogue_size()} tasks…")
        search.setClearButtonEnabled(True)
        search.textEdited.connect(lambda _text: self._search_timer.start())
        search.returnPressed.connect(self._search_now)
        row.addWidget(search, 1)
        self._search = search
        self._category_button = self._button("", self._choose_category, "picker")
        self._category_button.setToolTip("Show one category's tasks")
        row.addWidget(self._category_button)
        self._rarity_button = self._button("", self._choose_rarity, "picker")
        self._rarity_button.setToolTip("Show one rarity's tasks")
        row.addWidget(self._rarity_button)
        self._paint_filters()
        return row

    def show_in_heading(self, widget: QWidget) -> None:
        """Show ``widget`` in place of the heading (the Adventurer's Board's view switch)."""
        self._heading.hide()
        self._top.insertWidget(0, widget)

    def fit_to(self, *, short: bool, narrow: bool) -> None:
        """Show the compact form when the panel is one row tall or one column wide."""
        if self._filters is not None:
            self._filters.setVisible(not short)
        self._subtitle.setVisible(not narrow)

    # ----- drawing -----

    def refresh(self) -> None:
        """Rebuild the cards, staying on the same page."""
        page = self.gallery.current
        if self.main_quest is not None:
            self.main_quest.refresh()
        self.gallery.clear()
        if self.kind == self.DAILY:
            self._fill_daily()
        else:
            self._fill_duties()
        if self._search is not None:
            self._search.setPlaceholderText(f"Search {self.book.tasks.catalogue_size()} tasks…")
        self.gallery.show_page(page)

    def cards(self) -> list[TaskCard]:
        """Return the cards showing now."""
        return [w for w in self.gallery.widgets() if isinstance(w, TaskCard)]

    def query(self) -> str:
        """Return the search text."""
        return self._search.text().strip() if self._search is not None else ""

    def _fill_daily(self) -> None:
        query = self.query()
        found = self.book.tasks.daily(query, self._category, self._rarity)
        # Finished tasks leave the list until tomorrow; Records lists them (with undo).
        states = [state for state in found if not state.done_today]
        done = len(found) - len(states)
        if query:
            extra = f"  ·  {done} done today" if done else ""
            self._subtitle.setText(f"{len(states)} found{extra}")
        else:
            self._subtitle.setText(f"{len(states)} to go  ·  {done} done today")
        if not states:
            if done and not query:
                self._message(ALL_DONE_DAILY)
            elif done:
                self._message(f"Everything matching “{query}” is done today.")
            elif not query and self._category is None and self._rarity is None:
                self._message(NO_DAILY)
            else:
                self._message(
                    f"Nothing matches “{query}”." if query else "Nothing here with these filters.",
                    add_text=query,
                )
            return
        for state in states[:SEARCH_LIMIT]:
            self.gallery.add(TaskCard(self.host, state))
        hidden = len(states) - SEARCH_LIMIT
        if hidden > 0:
            self._message(f"+ {hidden} more.\nNarrow the search to see them.")

    def _fill_duties(self) -> None:
        palette = self.host.colours
        today = self.book.today()
        duties = self.book.tasks.weekly_duties()
        due_today = [duty for duty in duties if duty.day == today]
        done_today = sum(1 for duty in due_today if duty.done)
        weekday = f"{today:%A}"
        if due_today:
            self._subtitle.setText(f"{done_today} of {len(due_today)} due {weekday}")
        else:
            self._subtitle.setText(f"nothing due {weekday}")
        if not duties:
            self._message(NO_DUTIES)
            return
        # Done duties leave the list until they're next due; Records lists today's.
        waiting = [duty for duty in duties if not duty.done]
        if not waiting:
            self._message(ALL_DONE_DUTIES)
            return
        for duty in waiting:
            name = WEEKDAY_NAMES[duty.day.weekday()].upper()
            locked = None
            if duty.day == today:
                badge = ("TODAY", roles(palette).accent_text)
            elif duty.day > today:
                badge = (name, palette.muted)
                locked = f"is due {duty.day:%A}"
            else:
                badge = (f"MISSED {name}", palette.red)
                locked = f"was due {duty.day:%A}"
            self.gallery.add(TaskCard(self.host, duty.state, badge=badge, locked=locked))

    def _message(self, text: str, *, add_text: str = "") -> None:
        holder = QWidget()
        box = QVBoxLayout(holder)
        box.setContentsMargins(0, SPACE_S, 0, 0)
        box.setSpacing(SPACE_S)
        label = QLabel(text)
        label.setObjectName("small")
        box.addWidget(label)
        if add_text:
            add = self._button(
                f"＋ Add “{add_text}” as a new task", lambda: self._new_task(add_text), "secondary"
            )
            set_kind(add, size="small")
            box.addWidget(add)
        box.addStretch(1)
        self.gallery.add(holder, card=False)

    def _paint_filters(self) -> None:
        palette = self.host.colours
        self._category_button.setText(
            f"{self._category.label if self._category else 'All categories'}  ▾"
        )
        if self._rarity is None:
            self._rarity_button.setText("Any rarity  ▾")
            self._rarity_button.setStyleSheet("")
        else:
            colour = rarity_colour(self._rarity, palette)
            self._rarity_button.setText(f"●  {self._rarity.label}  ▾")
            self._rarity_button.setStyleSheet(f"color: {colour};")

    # ----- controls -----

    def _search_now(self) -> None:
        self._search_timer.stop()
        self.gallery.show_page(0)
        self.refresh()

    def _save_filters(self) -> None:
        self.host.call(
            self.book.set_setting,
            f"{self.kind}.filters",
            {
                "category": self._category.value if self._category else None,
                "rarity": self._rarity.value if self._rarity else None,
            },
        )

    def _choose_category(self) -> None:
        menu = QMenu(self)
        options: list[Category | None] = [None, *Category]
        for category in options:
            action = QAction(category.label if category else "All categories", menu)
            action.setCheckable(True)
            action.setChecked(category is self._category)
            action.triggered.connect(functools.partial(self._set_category, category))
            menu.addAction(action)
            if category is None:
                menu.addSeparator()
        menu.exec(self._category_button.mapToGlobal(self._category_button.rect().bottomLeft()))

    def _set_category(self, category: Category | None, _checked: bool = False) -> None:
        self._category = category
        self._save_filters()
        self._paint_filters()
        self._search_now()

    def _choose_rarity(self) -> None:
        palette = self.host.colours
        menu = QMenu(self)
        any_rarity = QAction("Any rarity", menu)
        any_rarity.setCheckable(True)
        any_rarity.setChecked(self._rarity is None)
        any_rarity.triggered.connect(functools.partial(self._set_rarity, None))
        menu.addAction(any_rarity)
        menu.addSeparator()
        for rarity in Rarity:
            action = QAction(
                dot_icon(rarity_colour(rarity, palette)),
                f"{rarity.label}  (+{rarity.xp} XP)",
                menu,
            )
            action.setCheckable(True)
            action.setChecked(rarity is self._rarity)
            action.triggered.connect(functools.partial(self._set_rarity, rarity))
            menu.addAction(action)
        menu.exec(self._rarity_button.mapToGlobal(self._rarity_button.rect().bottomLeft()))

    def _set_rarity(self, rarity: Rarity | None, _checked: bool = False) -> None:
        self._rarity = rarity
        self._save_filters()
        self._paint_filters()
        self._search_now()

    def _more_menu(self) -> None:
        start_fresh(self.host)

    def _new_task(self, title: str = "") -> None:
        self.host.new_task(title or self.query(), self._category)
