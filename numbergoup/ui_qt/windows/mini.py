"""The mini window (Qt): the phone's screens on the desktop, plus a way back to full view.

A top bar with the profile, its coin, **Full view** and ⋮ (pinning on top); then one
page at a time, chosen by the icon bar at
the foot (:mod:`~numbergoup.ui_qt.windows.mini_tabs`): Tasks (the phone's Town Square,
:mod:`~numbergoup.ui_qt.windows.mini_tasks`), then Notes, Journal, Calendar, Quests
and Coffers, the Town Square's own panels in their compact form
(:mod:`~numbergoup.ui_qt.windows.mini_pages`). The page shown is remembered. Its close
button quits the app, like the full window's.

It has a frame of its own (:mod:`~numbergoup.ui_qt.windows.mini_frame`): dragged by its
top bar, it docks to the left or right edge of its monitor when let go near one, or
floats free anywhere else; its edges resize it. It opens on the monitor the full window
was on, where it last sat there (relative to the monitor), and its place is remembered.
"""

from __future__ import annotations

import re
from dataclasses import replace
from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint, QSize, Qt, QTimer
from PySide6.QtGui import QCloseEvent, QResizeEvent, QScreen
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
from numbergoup.domain.window_place import Dock, Place, dock_for, docked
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
from numbergoup.ui_qt.display import on_wayland, windows_can_stay_on_top
from numbergoup.ui_qt.editors.journal_panel import JournalPanel
from numbergoup.ui_qt.editors.notes_panel import NotesPanel
from numbergoup.ui_qt.pictures import show_coins
from numbergoup.ui_qt.placement import area_of, put, rect_of, screen_of
from numbergoup.ui_qt.quest_board.panel import QuestBoardPanel
from numbergoup.ui_qt.style import set_kind, stylesheet
from numbergoup.ui_qt.transitions import changing
from numbergoup.ui_qt.widgets.tip import card
from numbergoup.ui_qt.widgets.tip import item as tip_item
from numbergoup.ui_qt.windows.mini_frame import BarDrag, EdgeGrips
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
"""Its size before 0.11, when it kept no place (read if there's no place yet)."""
PLACE_SETTING = "mini.place"
DOCK_SETTING = "mini.dock"
OLD_CORNER_SETTING = "mini.corner"
"""The corner it sat in before 0.11: its side is the dock it starts with."""
ON_TOP_SETTING = "mini.on_top"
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
        """Create the window (the caller places it with :meth:`place_on` and shows it)."""
        super().__init__(None, Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.host = host
        self._book = host.book
        self.setWindowTitle(f"{APP_NAME} mini")
        self.setMinimumSize(MIN_WIDTH, 420)
        self.setObjectName("page")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.resize(self._saved_size())
        self.on_top = bool(self._book.setting(ON_TOP_SETTING, True))
        old = self._book.setting(OLD_CORNER_SETTING, Dock.RIGHT.value)
        self.dock = Dock.from_stored(self._book.setting(DOCK_SETTING, old))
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
        self.grips = EdgeGrips(self, self._resized)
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
        self.grips.place()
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
        self.drag = BarDrag(self, bar, self._dropped)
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
            card(palette, "More", details=("Pin on top. Drag the bar to an edge to dock there",))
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

    # ----- where it sits -----

    def _saved_size(self) -> QSize:
        """Return the size it last had (from before 0.11 too), or about a phone's."""
        place = Place.from_text(self._book.setting(PLACE_SETTING, ""))
        if place is not None:
            return QSize(place.width, place.height)
        saved = self._book.setting(SIZE_SETTING, "")
        if isinstance(saved, str) and re.fullmatch(r"\d{3,5}x\d{3,5}", saved):
            width, height = (int(part) for part in saved.split("x"))
            return QSize(width, height)
        return DEFAULT_SIZE

    def place_on(self, screen: QScreen) -> None:
        """Put the window on ``screen`` where it last sat (on any monitor), docked if it was.

        The first time, it sits at the top of the screen's right edge.
        """
        saved = Place.from_text(self._book.setting(PLACE_SETTING, ""))
        size = self.size()
        area = area_of(screen)
        if saved is None:
            top = MARGIN
            saved = Place(screen.name(), area[2] - size.width(), top, size.width(), size.height())
        put(self, saved, screen)
        self._dock_now()

    def _dock_now(self) -> None:
        """Move the window flush to the edge it's docked to (nothing to do if it's free)."""
        if self.dock is Dock.FREE or on_wayland():
            return
        x, y, _width, _height = docked(
            rect_of(self.frameGeometry()), area_of(screen_of(self)), self.dock
        )
        self.move(QPoint(x, y))

    def _dropped(self) -> None:
        """Dock to the edge it was let go near, or float free; remember where."""
        if not on_wayland():
            area = area_of(screen_of(self))
            self.dock = dock_for(rect_of(self.frameGeometry()), area)
            self._dock_now()
        self.save_place()

    def _resized(self) -> None:
        """Stay flush to a docked edge after a resize, and remember the size."""
        self._dock_now()
        self.save_place()

    def save_place(self) -> None:
        """Remember where the window sits and whether it's docked."""
        frame = self.frameGeometry()
        area = area_of(screen_of(self))
        place = Place(
            screen_of(self).name(), frame.x() - area[0], frame.y() - area[1],
            self.width(), self.height(),
        )  # fmt: skip
        self.host.call(self._book.set_setting, PLACE_SETTING, place.to_text())
        self.host.call(self._book.set_setting, DOCK_SETTING, self.dock.value)

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt's name
        """Keep the edges' resizing strips along the edges."""
        super().resizeEvent(event)
        self.grips.place()

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt's name
        """Closing the mini window quits the app, as closing the full one does."""
        self.save_pending()
        super().closeEvent(event)
        self.host.quit_from_mini()
