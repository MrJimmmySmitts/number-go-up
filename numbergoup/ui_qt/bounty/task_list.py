"""The Bounty Board's task list (Qt): daily tasks, or weekly, monthly or yearly duties.

A Dailies / Weeklies / Monthlies / Yearlies switch picks the list, and a box
above it adds a task as you type it (Enter). The list scrolls; each task is its
full card, held to finish it. Search and the filters (set from the tools
column) narrow the daily list, and searching shows it.
"""

from __future__ import annotations

import contextlib
from typing import TYPE_CHECKING

from PySide6.QtWidgets import QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from numbergoup.design import SPACE_S, roles
from numbergoup.domain.categories import Category
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import DEFAULT_SKILL, suggest_skills
from numbergoup.domain.tasks import DutyState
from numbergoup.pocket.board import duty_marks
from numbergoup.ui_qt.bounty.suggestions import suggestion_rows
from numbergoup.ui_qt.gallery.task_card import CARD_HEIGHT, TaskCard
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.widgets.row_list import RowList
from numbergoup.ui_qt.widgets.view_switch import ViewSwitch

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import BoardHost

DAILY, WEEKLY, MONTHLY, YEARLY = "daily", "duties", "monthly", "yearly"
LISTS = {DAILY: "Dailies", WEEKLY: "Weeklies", MONTHLY: "Monthlies", YEARLY: "Yearlies"}
LIST_TIPS = {
    DAILY: "Today's daily tasks; finished ones come back tomorrow",
    WEEKLY: "This week's duties, each on its day",
    MONTHLY: "This month's tasks, each on its day of the month",
    YEARLY: "This year's tasks, each on its date",
}
LIST_SETTING = "bounty.list"
"""Which list the board shows (stays on this device)."""
FILTER_SETTING = "daily.filters"  # as the old daily board stored them, so they carry over
SEARCH_LIMIT = 60
ALL_DONE_DAILY = "All done for today!\nThey'll be back tomorrow. Records lists what you did."
ALL_DONE_DUTIES = "All caught up on this week's duties.\nEach comes back on its next due day."
NO_DUTIES = "No weekly duties yet.\nRight-click any task  ›  Schedule to give it a day."
ALL_DONE_MONTHLY = "All caught up on this month's tasks.\nEach comes back next month."
NO_MONTHLY = (
    "No monthly tasks yet.\nRight-click any task  ›  Schedule  ›  Monthly to give it a day."
)
ALL_DONE_YEARLY = "All caught up on this year's tasks.\nEach comes back next year."
NO_YEARLY = "No yearly tasks yet.\nRight-click any task  ›  Schedule  ›  Yearly to give it a date."
EMPTY = {
    WEEKLY: (NO_DUTIES, ALL_DONE_DUTIES),
    MONTHLY: (NO_MONTHLY, ALL_DONE_MONTHLY),
    YEARLY: (NO_YEARLY, ALL_DONE_YEARLY),
}
"""What each list of duties says with none at all, and with all of them done."""
NO_DAILY = "No daily tasks yet.\nThe routine survey, in the tools beside this, helps pick some."


class TaskList(QWidget):
    """The Dailies or a list of duties, a scrolling column of task cards, with a quick-add box."""

    def __init__(self, host: BoardHost, parent: QWidget | None = None) -> None:
        """Build the list on the one it last showed; call :meth:`refresh` after tasks change."""
        super().__init__(parent)
        self.host = host
        self.book = host.book
        self.query = ""
        self.category: Category | None = None
        self.rarity: Rarity | None = None
        stored = self.book.setting(FILTER_SETTING, {})
        if isinstance(stored, dict):
            with contextlib.suppress(ValueError):
                self.category = Category(stored["category"]) if stored.get("category") else None
                self.rarity = Rarity(stored["rarity"]) if stored.get("rarity") else None
        chosen = self.book.setting(LIST_SETTING, DAILY)
        self.list_key = chosen if chosen in LISTS else DAILY
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(SPACE_S)
        self.switch = ViewSwitch(self.list_key, LISTS, LIST_TIPS)
        self.switch.chosen.connect(self.show_list)
        box.addWidget(self.switch)
        self.quick_add = QLineEdit()
        self.quick_add.setPlaceholderText("＋  Add a task, then press Enter")
        self.quick_add.setToolTip(
            "Type a task and press Enter: it joins the dailies as a common task, its stats "
            "guessed from the words. Right-click it later to change anything."
        )
        self.quick_add.returnPressed.connect(self.add)
        box.addWidget(self.quick_add)
        self.subtitle = QLabel("")
        self.subtitle.setObjectName("small")
        box.addWidget(self.subtitle)
        self.rows = RowList()
        box.addWidget(self.rows, 1)
        self.refresh()

    # ----- choosing -----

    def show_list(self, key: str) -> None:
        """Show list ``key`` (the Dailies, Weeklies, Monthlies or Yearlies); remember which."""
        if key not in LISTS:
            return
        self.list_key = key
        self.switch.show_view(key)
        self.host.call(self.book.set_setting, LIST_SETTING, key)
        self.refresh()

    def set_filters(self, query: str, category: Category | None, rarity: Rarity | None) -> None:
        """Narrow the daily list (and show it): search text, a category and a rarity."""
        changed = (category, rarity) != (self.category, self.rarity)
        self.query, self.category, self.rarity = query.strip(), category, rarity
        if changed:
            self.host.call(
                self.book.set_setting,
                FILTER_SETTING,
                {
                    "category": category.value if category else None,
                    "rarity": rarity.value if rarity else None,
                },
            )
        if self.list_key != DAILY and (self.query or changed):
            self.show_list(DAILY)
        else:
            self.refresh()

    def add(self) -> None:
        """Add the quick-add box's words as a common daily task."""
        text = self.quick_add.text().strip()
        if not text:
            return
        skills = suggest_skills(text) or (DEFAULT_SKILL,)
        if self.host.call(self.book.tasks.add, text, Rarity.COMMON, skills) is not None:
            self.quick_add.clear()
            self.host.say(f"Added: {text}")

    # ----- drawing -----

    def cards(self) -> list[TaskCard]:
        """Return the cards showing now."""
        return [row for row in self.rows.rows() if isinstance(row, TaskCard)]

    def refresh(self) -> None:
        """Redraw the list showing."""
        rows = self._daily() if self.list_key == DAILY else self._duties(self.list_key)
        for row in rows:
            if isinstance(row, TaskCard):
                row.setFixedHeight(CARD_HEIGHT)
        self.rows.show_rows(rows)

    def _daily(self) -> list[QWidget]:
        query = self.query
        found = self.book.tasks.daily(query, self.category, self.rarity)
        # Finished tasks leave the list until tomorrow; Records lists them (with undo).
        states = [state for state in found if not state.done_today]
        done = len(found) - len(states)
        if query:
            extra = f"  ·  {done} done today" if done else ""
            self.subtitle.setText(f"{len(states)} found for “{query}”{extra}")
        else:
            self.subtitle.setText(f"{len(states)} to go  ·  {done} done today")
        if not states:
            unfiltered = not query and self.category is None and self.rarity is None
            more = suggestion_rows(self.host) if done and unfiltered else []
            return [self._daily_message(done), *more]
        rows: list[QWidget] = [TaskCard(self.host, state) for state in states[:SEARCH_LIMIT]]
        hidden = len(states) - SEARCH_LIMIT
        if hidden > 0:
            rows.append(_message(f"+ {hidden} more. Narrow the search to see them."))
        return rows

    def _daily_message(self, done: int) -> QWidget:
        query = self.query
        if done and not query:
            return _message(ALL_DONE_DAILY)
        if done:
            return _message(f"Everything matching “{query}” is done today.")
        if not query and self.category is None and self.rarity is None:
            return _message(NO_DAILY)
        if not query:
            return _message("Nothing here with these filters.")
        holder = _message(f"Nothing matches “{query}”.")
        add = QPushButton(f"＋ Add “{query}” as a new task")
        add.setToolTip("Open the new task window with these words")
        set_kind(add, kind="secondary", size="small")
        add.clicked.connect(lambda _checked=False: self.host.new_task(query, self.category))
        layout = holder.layout()
        if layout is not None:
            layout.addWidget(add)
        return holder

    def _duties(self, key: str) -> list[QWidget]:
        """Return the Weeklies, Monthlies or Yearlies (``key``), those not yet done."""
        palette = self.host.colours
        today = self.book.today()
        duties = self._listed(key)
        due_today = [duty for duty in duties if duty.day == today]
        done_today = sum(1 for duty in due_today if duty.done)
        weekday = f"{today:%A}"
        if due_today:
            self.subtitle.setText(f"{done_today} of {len(due_today)} due {weekday}")
        else:
            self.subtitle.setText(f"nothing due {weekday}")
        none_yet, all_done = EMPTY[key]
        if not duties:
            return [_message(none_yet)]
        # Done duties leave the list until they're next due; Records lists today's.
        waiting = [duty for duty in duties if not duty.done]
        if not waiting:
            return [_message(all_done)]
        colours = {"": roles(palette).accent_text, "due": palette.muted, "late": palette.red}
        rows: list[QWidget] = []
        for duty in waiting:
            name, due, late = duty_marks(duty.day, today, dated=key != WEEKLY)
            colour = colours["late" if late else "due" if due else ""]
            rows.append(TaskCard(self.host, duty.state, badge=(name, colour),
                                 locked=due or None, late=late or None))  # fmt: skip
        return rows

    def _listed(self, key: str) -> list[DutyState]:
        """Return list ``key``'s duties from the book, done ones too."""
        if key == MONTHLY:
            return self.book.tasks.monthly_tasks()
        if key == YEARLY:
            return self.book.tasks.yearly_tasks()
        return self.book.tasks.weekly_duties()


def _message(text: str) -> QWidget:
    """Return a few words in place of the list (nothing to show, or more than shown)."""
    holder = QWidget()
    box = QVBoxLayout(holder)
    box.setContentsMargins(0, SPACE_S, 0, 0)
    box.setSpacing(SPACE_S)
    label = QLabel(text)
    label.setObjectName("small")
    label.setWordWrap(True)
    box.addWidget(label)
    return holder
