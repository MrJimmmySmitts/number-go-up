"""The mini window (Qt): the phone's screens on the desktop, plus a way back to full view.

A top bar with the profile, its coin, **Full view** and ⋮ (pinning on top, and the
corner of the screen it sits in); then one page at a time, chosen by the icon bar at
the foot (:mod:`~numbergoup.ui_qt.windows.mini_tabs`): Tasks (the phone's Town Square,
:mod:`~numbergoup.ui_qt.windows.mini_tasks`), then Notes, Journal, Calendar, Quests
and Coffers, the Town Square's own panels in their compact form
(:mod:`~numbergoup.ui_qt.windows.mini_pages`). The page shown is remembered. Its close
button quits the app, like the full window's.
"""

from __future__ import annotations

import contextlib
import re
from dataclasses import replace
from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint, QSize, Qt, QTimer
from PySide6.QtGui import QCloseEvent, QGuiApplication
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from numbergoup.design import SPACE_M, SPACE_S, SPACE_XS, TITLE_SMALL
from numbergoup.domain.constants import APP_NAME
from numbergoup.domain.corner import Corner
from numbergoup.service.hub import (
    TOPIC_BUDGET,
    TOPIC_EVENTS,
    TOPIC_JOURNAL,
    TOPIC_LICENCE,
    TOPIC_NOTES,
    TOPIC_QUESTS,
)
from numbergoup.ui_qt.budget.panel import BudgetPanel
from numbergoup.ui_qt.calendar.panel import CalendarPanel
from numbergoup.ui_qt.character import CHARACTER_NAME, DEFAULT_NAME
from numbergoup.ui_qt.display import windows_can_stay_on_top
from numbergoup.ui_qt.editors.journal_panel import JournalPanel
from numbergoup.ui_qt.editors.notes_panel import NotesPanel
from numbergoup.ui_qt.pictures import show_coins
from numbergoup.ui_qt.quest_board.panel import QuestBoardPanel
from numbergoup.ui_qt.style import set_kind, stylesheet
from numbergoup.ui_qt.transitions import changing
from numbergoup.ui_qt.widgets.tip import card
from numbergoup.ui_qt.widgets.tip import item as tip_item
from numbergoup.ui_qt.windows.mini_pages import MiniPanelHost, locked_page, make_page
from numbergoup.ui_qt.windows.mini_parts import named
from numbergoup.ui_qt.windows.mini_tabs import (
    CALENDAR,
    COFFERS,
    JOURNAL,
    KEYS,
    NOTES,
    PAGES,
    QUEST_BOARD,
    TASKS,
    MiniTabs,
    page_or_tasks,
)
from numbergoup.ui_qt.windows.mini_tasks import MiniTasks
from numbergoup.wording.coin import coin_text
from numbergoup.wording.item_cards import coin_card

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import MiniHost
    from numbergoup.ui_qt.windows.mini_rows import MiniRow

DEFAULT_SIZE = QSize(380, 720)
"""About a phone's shape."""
MIN_WIDTH = 360
"""A phone's width: every page's rows fit it (it overrides what the pages would ask)."""
MARGIN = 12
STATUS_MS = 6000
SIZE_SETTING = "mini.size"
ON_TOP_SETTING = "mini.on_top"
CORNER_SETTING = "mini.corner"
PAGE_SETTING = "mini.page"
FULL_VIEW = "⤢ Full view"
REFRESHES = {
    TOPIC_NOTES: NOTES,
    TOPIC_JOURNAL: JOURNAL,
    TOPIC_EVENTS: CALENDAR,
    TOPIC_QUESTS: QUEST_BOARD,
    TOPIC_BUDGET: COFFERS,
}
"""Which page a change elsewhere (the full window, a phone) redraws."""


class MiniWindow(QWidget):
    """The phone's screens in a small window beside your work."""

    def __init__(self, host: MiniHost) -> None:
        """Create the window (the caller shows it) and place it in its corner."""
        super().__init__(None, Qt.WindowType.Window)
        self.host = host
        self._book = host.book
        self.setWindowTitle(f"{APP_NAME} mini")
        self.setMinimumSize(MIN_WIDTH, 420)
        self.setObjectName("page")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        saved = self._book.setting(SIZE_SETTING, "")
        if isinstance(saved, str) and re.fullmatch(r"\d{3,5}x\d{3,5}", saved):
            width, height = (int(part) for part in saved.split("x"))
            self.resize(width, height)
        else:
            self.resize(DEFAULT_SIZE)
        self.on_top = bool(self._book.setting(ON_TOP_SETTING, True))
        self.corner = Corner.TOP_RIGHT
        with contextlib.suppress(ValueError):
            self.corner = Corner(self._book.setting(CORNER_SETTING, Corner.TOP_RIGHT.value))
        self._apply_on_top()
        self._status_timer = QTimer(self)
        self._status_timer.setSingleShot(True)
        self._status_timer.timeout.connect(self._clear_status)
        self.panel_host = MiniPanelHost(
            host, self, lambda message, error: self.say(message, error=error)
        )
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)
        self._content: QWidget | None = None
        self.pages: dict[str, QWidget] = {}
        self.rebuild()

    # ----- building -----

    def rebuild(self) -> None:
        """Redraw in the current palette (after a theme change, too)."""
        self.save_pending()
        palette = self.host.colours
        self.setStyleSheet(stylesheet(palette))
        if self._content is not None:
            self._layout.removeWidget(self._content)
            self._content.deleteLater()
        self.pages = {}
        content = QWidget()
        box = QVBoxLayout(content)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        box.addWidget(self._top_bar())
        self.stack = QStackedWidget()
        box.addWidget(self.stack, 1)
        self.status = named(QLabel(""), "status")
        self.status.setContentsMargins(SPACE_M, SPACE_XS, SPACE_M, SPACE_S)
        box.addWidget(self.status)
        self.page = page_or_tasks(self._book.setting(PAGE_SETTING, TASKS))
        self.tabs = MiniTabs(palette, self.page)
        self.tabs.chosen.connect(self.show_page)
        box.addWidget(self.tabs)
        self._layout.addWidget(content)
        self._content = content
        self.tasks = MiniTasks(self.host, self.say)
        self.pages[TASKS] = self.tasks
        self.stack.addWidget(self.tasks)
        self._show(self.page)
        self.refresh()

    def _top_bar(self) -> QWidget:
        """The phone's top bar: the profile's name, its coin, **Full view** and ⋮."""
        palette = self.host.colours
        bar = named(QFrame(), "miniBar")
        bar.setStyleSheet(
            f"QFrame#miniBar {{ background: {palette.surface};"
            f" border-bottom: 1px solid {palette.border}; }}"
        )
        row = QHBoxLayout(bar)
        row.setContentsMargins(SPACE_M, SPACE_S, SPACE_S, SPACE_S)
        row.setSpacing(SPACE_S)
        name = QLabel(str(self._book.setting(CHARACTER_NAME, DEFAULT_NAME)))
        name.setStyleSheet(f"font-size: {TITLE_SMALL.size}px; font-weight: 600;")
        row.addWidget(name, 1)
        self.coin = QLabel("")
        self.coin.setStyleSheet(f"font-weight: 600; color: {palette.amber};")
        row.addWidget(self.coin)
        self.full = QPushButton(FULL_VIEW)
        self.full.setToolTip("Back to the full Town Square")
        set_kind(self.full, kind="primary", size="small")
        self.full.clicked.connect(lambda _checked=False: self.host.close_mini())
        row.addWidget(self.full)
        self.more = QPushButton("⋮")
        set_kind(self.more, kind="ghost", size="small")
        self.more.setToolTip(
            card(palette, "More", details=("Pin on top, and where the window sits",))
        )
        self.more.clicked.connect(lambda _checked=False: self._more_menu())
        row.addWidget(self.more)
        return bar

    # ----- pages -----

    def _page(self, key: str) -> QWidget:
        """Return page ``key``, building it the first time (or its lock while it's locked)."""
        if key not in self.pages:
            feature = next(page.feature for page in PAGES if page.key == key)
            if feature is not None and feature in self._book.licence.locked():
                page = locked_page(feature, self._open_licence)
            else:
                page = make_page(key, self.panel_host)
            self.pages[key] = page
            self.stack.addWidget(page)
        return self.pages[key]

    def _open_licence(self) -> None:
        self.host.open_licence()  # looked up when clicked

    def _show(self, key: str) -> None:
        self.page = key
        self.stack.setCurrentWidget(self._page(key))
        self.tabs.choose(key)

    def show_page(self, key: str) -> None:
        """Show page ``key`` (saving what's typed on the one shown), and remember it."""
        if key not in KEYS or key == self.page:
            return
        self.save_pending()
        with changing(self.stack):
            self._show(key)
        self.host.call(self._book.set_setting, PAGE_SETTING, key)

    def save_pending(self) -> None:
        """Save journal bullets and any unsaved note now (before going, or a redraw)."""
        notes = self.pages.get(NOTES)
        if isinstance(notes, NotesPanel):
            notes.save_if_needed()
        journal = self.pages.get(JOURNAL)
        if isinstance(journal, JournalPanel):
            journal.flush()

    # ----- after a change -----

    def refresh(self) -> None:
        """Redraw what depends on tasks and XP: the coin and the Tasks page."""
        palette = self.host.colours
        coins = coin_text(self._book.coin.balance())
        show_coins(self.coin, coins)
        self.coin.setToolTip(tip_item(palette, replace(coin_card(), title=f"{coins} to spend")))
        self.tasks.refresh()

    def changed(self, topic: str) -> None:
        """Redraw the page a change was to, if it's been built; a new licence rebuilds them."""
        if topic == TOPIC_LICENCE:
            self.rebuild()
            return
        page = self.pages.get(REFRESHES.get(topic, ""))
        if isinstance(page, NotesPanel):
            page.refresh_list()
        elif isinstance(page, JournalPanel):
            page.show_entries()
        elif isinstance(page, (CalendarPanel, QuestBoardPanel, BudgetPanel)):
            page.refresh()

    def rows(self) -> list[MiniRow]:
        """Return the Tasks page's rows showing now."""
        return self.tasks.rows()

    def _clear_status(self) -> None:
        self.status.setText("")

    def say(self, message: str, *, error: bool = False) -> None:
        """Show a short message at the foot, as the phone's toast."""
        self.status.setText(message)
        set_kind(self.status, error=error)
        self._status_timer.start(STATUS_MS)

    def _more_menu(self) -> None:
        menu = QMenu(self)
        if windows_can_stay_on_top():  # Wayland can't keep a window on top
            pin = menu.addAction("Pin on top")
            pin.setCheckable(True)
            pin.setChecked(self.on_top)
            pin.triggered.connect(lambda _checked=False: self.toggle_on_top())
        corner = menu.addAction(f"Position: {self.corner.label}")
        corner.triggered.connect(lambda _checked=False: self.cycle_corner())
        menu.exec(self.more.mapToGlobal(self.more.rect().bottomLeft()))

    def toggle_on_top(self) -> None:
        """Pin the window above others, or not."""
        self.on_top = not self.on_top
        self.host.call(self._book.set_setting, ON_TOP_SETTING, self.on_top)
        self._apply_on_top()
        self.show()

    def _apply_on_top(self) -> None:
        """Pin the window on top if asked and the display allows it (never under Wayland)."""
        self.setWindowFlag(
            Qt.WindowType.WindowStaysOnTopHint, self.on_top and windows_can_stay_on_top()
        )

    def cycle_corner(self) -> None:
        """Move to the next corner of the screen (or leave it where it is)."""
        self.corner = self.corner.next()
        self.host.call(self._book.set_setting, CORNER_SETTING, self.corner.value)
        self.place_in_corner()

    def place_in_corner(self) -> None:
        """Move to the chosen corner of the screen."""
        if self.corner is Corner.FREE:
            return
        screen = (self.screen() or QGuiApplication.primaryScreen()).availableGeometry()
        frame = self.frameGeometry()
        x = screen.left() + MARGIN
        y = screen.top() + MARGIN
        if self.corner in (Corner.TOP_RIGHT, Corner.BOTTOM_RIGHT):
            x = screen.right() - frame.width() - MARGIN
        if self.corner in (Corner.BOTTOM_LEFT, Corner.BOTTOM_RIGHT):
            y = screen.bottom() - frame.height() - MARGIN
        self.move(QPoint(max(x, screen.left()), max(y, screen.top())))

    def size_text(self) -> str:
        """Return the window's size as ``WIDTHxHEIGHT``."""
        return f"{self.width()}x{self.height()}"

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt's name
        """Closing the mini window quits the app, as closing the full one does."""
        self.save_pending()
        super().closeEvent(event)
        self.host.quit_from_mini()
