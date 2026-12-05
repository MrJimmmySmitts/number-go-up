"""The main window, The Tavern: title bar, the panels, status line. Opens maximised.

The title bar (:mod:`~numbergoup.ui_qt.tavern.title_bar`) has Records, Unlock
Mode, Settings (sound, volume, theme, linking a phone) and Mini view. The panels
(the character strip, the Taproom, Add tasks, daily tasks, weekly duties,
challenges, the bullet journal and notes) sit in a grid laid out by the profile's saved
:class:`~numbergoup.tavern.Layout`; Unlock Mode moves and resizes them. The task
panels use press-and-hold to complete, with rewards and a task menu. It also
opens the Records window, the new-task dialog and Mini view. The Taproom's
full page takes the panels' place until Back or Esc, and so does the routine
survey (a new profile opens on it).

Each concern lives in its own module under :mod:`numbergoup.ui_qt.main_window`;
this window builds them and wires them together.
"""

from __future__ import annotations

import contextlib
import sqlite3
from collections.abc import Callable
from datetime import date
from typing import Any, TypeVar

from PySide6.QtCore import QEvent, QPoint, Qt, Signal
from PySide6.QtGui import QCloseEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import QMainWindow, QWidget
from sketchkit.palette import Palette

from numbergoup.domain.categories import Category
from numbergoup.domain.constants import APP_NAME
from numbergoup.domain.tasks import TaskState
from numbergoup.games.cabinets import Cabinet
from numbergoup.palette import DARK, LIGHT
from numbergoup.service.book import Book
from numbergoup.service.hub import (
    TOPIC_ARCADE,
    TOPIC_JOURNAL_XP,
    TOPIC_NOTES,
    TOPIC_TAPROOM,
    TOPIC_TASKS,
)
from numbergoup.sound import MAX_VOLUME, SoundPlayer
from numbergoup.tavern import Layout
from numbergoup.ui_qt.arcade.shelf import spec_for
from numbergoup.ui_qt.hold import HoldController, HoldTarget
from numbergoup.ui_qt.main_window.completion import complete_held
from numbergoup.ui_qt.main_window.days import DayWatch, JournalTierWatch
from numbergoup.ui_qt.main_window.frame import day_summary, keep_maximised, retire, styled_page
from numbergoup.ui_qt.main_window.layout import UNLOCK_HINT, TavernLayout
from numbergoup.ui_qt.main_window.pages import Page, TavernPages
from numbergoup.ui_qt.main_window.panels import TavernPanels
from numbergoup.ui_qt.main_window.phones import Phones
from numbergoup.ui_qt.main_window.status import StatusLine, run_reporting
from numbergoup.ui_qt.main_window.window_slot import WindowSlot
from numbergoup.ui_qt.phone_link import PhoneLink
from numbergoup.ui_qt.rewards import reward
from numbergoup.ui_qt.task_menu import build_task_menu
from numbergoup.ui_qt.tavern.title_bar import TitleBar
from numbergoup.ui_qt.windows.link_window import LinkWindow
from numbergoup.ui_qt.windows.mini import MiniWindow
from numbergoup.ui_qt.windows.new_task_dialog import NewTaskDialog
from numbergoup.ui_qt.windows.records import RecordsWindow

T = TypeVar("T")


class MainWindow(QMainWindow):
    """The full window for one open profile."""

    closed = Signal()
    """Emitted after the window closes (and its database is closed)."""

    def __init__(
        self, book: Book, link: Callable[[MainWindow], PhoneLink | None] | None = None
    ) -> None:
        """Build the window around ``book``.

        ``link`` makes the profile's :class:`PhoneLink` for this window; without
        one there's no "Link a phone" (an unencrypted profile can't be linked).
        """
        super().__init__()
        self._book = book
        self.sounds = SoundPlayer(
            book.data_folder / "sounds",
            bool(book.setting("sound", True)),
            book.setting("sound.volume", MAX_VOLUME),
        )
        self.day_watch = DayWatch(self, book, self._new_day)
        self.panels: TavernPanels | None = None
        self.pages: TavernPages | None = None
        self.title_bar: TitleBar | None = None
        self.tavern_layout = TavernLayout(book, self)
        self._records = WindowSlot(lambda: RecordsWindow(self))
        self._mini = WindowSlot(lambda: MiniWindow(self))
        self.phones = Phones(link(self) if link is not None else None, self)
        self._journal_day = book.today()
        self._journal_tier = JournalTierWatch(book)
        self._status: StatusLine | None = None
        self._holds = HoldController(self, self.sounds, self.say, self._complete)

        self.setWindowTitle(f"{APP_NAME} · The Tavern")
        book.subscribe(self._on_change)
        self._build()
        QShortcut(QKeySequence.StandardKey.Save, self, self._save_note)
        with contextlib.suppress(OSError, sqlite3.Error):
            book.back_up()
        if book.notice:
            self.say(book.notice, seconds=20)
        if book.routine.due:
            self.open_survey(first_run=True)
        self.phones.start()

    # ----- what components may use (see ui_qt.host) -----

    @property
    def book(self) -> Book:
        """Return the open profile's services."""
        return self._book

    @property
    def colours(self) -> Palette:
        """Return the current palette."""
        return DARK if self._book.setting("theme", "light") == "dark" else LIGHT

    @property
    def phone_link(self) -> PhoneLink:
        """Return the open profile's link to its phones."""
        return self.phones.link

    @property
    def can_link(self) -> bool:
        """Return whether this profile can be linked to a phone."""
        return self.phones.can_link

    def dialog_parent(self) -> QWidget:
        """Return the window dialogs should sit over."""
        return self

    def say(self, message: str, *, error: bool = False, seconds: int = 6) -> None:
        """Show ``message`` in the status line for a few seconds."""
        if self._status is not None:
            self._status.show_message(message, error=error, seconds=seconds)

    def call(self, operation: Callable[..., T], *args: Any) -> T | None:
        """Run a data operation, reporting problems in the status line.

        Returns the operation's result, or ``None`` if it failed. Operations that
        return nothing give back ``True`` on success.
        """
        return run_reporting(self.say, operation, *args)

    # ----- building (see ui_qt.main_window.panels and .pages) -----

    def _build(self) -> None:
        """(Re)build everything in the current palette."""
        palette = self.colours
        page, column = styled_page(palette)
        self.title_bar = TitleBar(self)
        column.addWidget(self.title_bar)
        self.panels = TavernPanels.build(
            self, self._journal_day, self.tavern_layout.size_choices, palette
        )
        self.tavern_layout.arrange(self.panels.grid)
        self.pages = TavernPages(self, self.panels.grid)
        column.addWidget(self.pages, 1)
        self._status = StatusLine()
        column.addWidget(self._status)
        old = self.takeCentralWidget()
        self.setCentralWidget(page)
        if old is not None:
            retire(old)
        self._render_summary()

    # ----- The Tavern's layout (see ui_qt.main_window.layout) -----

    @property
    def unlocked(self) -> bool:
        """Return whether Unlock Mode is on."""
        return self.tavern_layout.unlocked

    def set_unlocked(self, on: bool) -> None:
        """Turn Unlock Mode on (panels can be moved and resized) or off (saving the layout)."""
        if not self.tavern_layout.would_change(on):
            return
        if on:
            self.save_pending()
            self.close_taproom()  # Unlock Mode arranges the panels, so show them
        self.tavern_layout.set_unlocked(on)
        if self.title_bar is not None:
            self.title_bar.show_unlocked(on)
        self.say(UNLOCK_HINT if on else "Layout saved.", seconds=30 if on else 4)

    def reset_layout(self) -> None:
        """Put the panels back where a new profile has them."""
        self.tavern_layout.reset()

    @property
    def layout_shown(self) -> Layout:
        """Return the Tavern's current layout."""
        return self.tavern_layout.shown

    # ----- refreshing -----

    def _on_change(self, topic: str) -> None:
        if topic == TOPIC_TASKS:
            self.refresh(animate=True)
        elif topic in {TOPIC_TAPROOM, TOPIC_ARCADE}:
            self._refresh_taproom()
        elif topic == TOPIC_JOURNAL_XP:
            self._journal_changed()
        elif topic == TOPIC_NOTES and self.panels is not None:
            self.panels.notes.refresh_list()

    def _journal_changed(self) -> None:
        """Light refresh after bullets change; reward the journal reaching a rarer tier."""
        if self.panels is not None:
            self.panels.strip.refresh(animate=True)
        self._render_summary()
        if self.panels is not None:
            self.panels.journal.update_count()
        self._refresh_windows()
        rose = self._journal_tier.rose()
        if rose is None:
            return
        state, outcome = rose
        page = self.centralWidget()
        if page is not None and self.panels is not None:
            pill = self.panels.journal.tier_pill
            origin = pill.mapTo(page, QPoint(0, pill.height() + 4))
            reward(page, origin, outcome, self.colours, self.sounds)
        if state.tier is not None:
            self.say(f"Journal reached {state.tier.label} today.")

    def _save_note(self) -> None:
        if self.panels is not None:
            self.panels.notes.save()

    def save_pending(self) -> None:
        """Save journal bullets and any unsaved note now."""
        if self.panels is not None:
            self._journal_day = self.panels.save_pending()

    def refresh(self, *, animate: bool = True) -> None:
        """Redraw everything that depends on logged tasks and XP."""
        if self.panels is not None:
            self.panels.refresh(animate=animate)
        self._render_summary()
        if self.pages is not None and self.pages.survey_open:
            self.pages.survey.refresh()
        self._refresh_taproom()
        self._refresh_windows()

    def _refresh_taproom(self) -> None:
        """Show the latest coin (tasks earn it) and takings."""
        if self.panels is not None:
            self.panels.taproom.refresh()
        if self.pages is not None:
            self.pages.refresh_taproom()

    def _refresh_windows(self) -> None:
        for window in (self.records, self.mini):
            if window is not None:
                window.refresh()

    def _render_summary(self) -> None:
        if self.title_bar is not None:
            self.title_bar.set_info(day_summary(self._book))

    def _new_day(self, previous: date, today: date) -> None:
        """Roll over at midnight."""
        if self.panels is not None and self.panels.journal.day == previous:
            self.panels.journal.show_day(today)
        self._journal_tier.reset()
        with contextlib.suppress(OSError, sqlite3.Error):
            self._book.back_up()
        self.refresh(animate=False)

    # ----- press and hold to complete (see ui_qt.hold, ui_qt.main_window.completion) -----

    def begin_hold(self, target: HoldTarget) -> None:
        """Start charging a task; it completes if held until the ring is full."""
        self._holds.begin(target)

    def end_hold(self, target: HoldTarget, *, quiet: bool = False) -> None:
        """Cancel the charge if the task was let go of too soon."""
        self._holds.end(target, quiet=quiet)

    def _complete(self, target: HoldTarget) -> None:
        """Log the held task and show what it earned."""
        page = self.centralWidget()
        if page is not None:
            complete_held(self, page, target)

    # ----- task menu and actions (see ui_qt.task_menu) -----

    def task_menu(self, position: QPoint, state: TaskState) -> None:
        """Show the right-click menu for a task at the screen point ``position``."""
        build_task_menu(self, state).exec(position)

    def undo_task(self, task_id: int) -> None:
        """Take back today's completion of a task (and its XP); it returns to its list."""
        if self.call(self._book.tasks.undo_log, task_id) is not None:
            self.sounds.play("undo")
            self.say("Undone; its XP was taken back.")

    def new_task(self, title: str = "", category: Category | None = None) -> NewTaskDialog:
        """Open the dialog for adding your own task, pre-filled if given."""
        dialog = NewTaskDialog(self, title, category)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.open()  # window-modal, without blocking
        return dialog

    # ----- header actions (see ui_qt.main_window.window_slot) -----

    def toggle_theme(self) -> None:
        """Switch between light and dark, rebuilding the window."""
        dark = self.colours is DARK
        self.save_pending()
        self.set_unlocked(False)
        self.call(self._book.set_setting, "theme", "light" if dark else "dark")
        self._build()
        if self._book.routine.due:
            self.open_survey(first_run=True)
        if self.records is not None:
            self.records.rebuild()
        self.phones.restyle()

    @property
    def records(self) -> RecordsWindow | None:
        """Return the Records window, if it's open."""
        return self._records.window

    def open_records(self) -> None:
        """Show the Records window."""
        self._records.open()

    def close_records(self) -> None:
        """Forget the Records window once it has closed."""
        self._records.forget()

    @property
    def mini(self) -> MiniWindow | None:
        """Return the small always-on-top window, if it's showing."""
        return self._mini.window

    def open_mini(self) -> None:
        """Swap the full window for the small always-on-top one."""
        self.save_pending()
        self.set_unlocked(False)
        mini = self._mini.get()
        self.hide()
        mini.show()
        mini.place_in_corner()
        mini.raise_()

    def close_mini(self) -> None:
        """Close the small window and bring back the full one."""
        mini = self._mini.take()
        if mini is not None:
            self.call(self._book.set_setting, "mini.size", mini.size_text())
            mini.hide()
            mini.deleteLater()
        self.showMaximized()
        self.raise_()
        self.refresh(animate=False)

    # ----- phones (see ui_qt.main_window.phones) -----

    @property
    def link_window(self) -> LinkWindow | None:
        """Return the "Link a phone" window, if it's open."""
        return self.phones.window

    def open_link(self) -> None:
        """Show the "Link a phone" window."""
        self.phones.open_window()

    def close_link(self) -> None:
        """Forget the "Link a phone" window once it has closed."""
        self.phones.forget_window()

    # ----- the Taproom, its games and the routine survey (see ui_qt.main_window.pages) -----

    def _open_page(self, page: Page) -> None:
        """Show ``page`` in place of the panels."""
        if self.pages is None:
            return
        self.save_pending()
        self.set_unlocked(False)
        self.pages.show_page(page)

    @property
    def taproom_open(self) -> bool:
        """Return whether the Taproom's page is showing in place of the panels."""
        return self.pages is not None and self.pages.taproom_open

    def open_taproom(self) -> None:
        """Show the full Taproom page in place of the Tavern's panels."""
        if self.pages is not None:
            self._open_page(self.pages.taproom)

    def close_taproom(self) -> None:
        """Go back from the Taproom (or one of its games) to the Tavern's panels."""
        if self.pages is not None and self.pages.show_panels():
            self._refresh_taproom()

    @property
    def game_open(self) -> bool:
        """Return whether a game's page (an arcade game's, or the Garden Shed) is showing."""
        return self.pages is not None and self.pages.game_open

    def open_game(self, cabinet: Cabinet) -> None:
        """Show ``cabinet``'s game in place of the Tavern's panels (if it's been built)."""
        pages = self.pages
        if cabinet is Cabinet.SHED and pages is not None:
            self._open_page(pages.shed)
            return
        spec = spec_for(cabinet)
        if spec is None or pages is None:
            self.say(f"{cabinet.label} is coming soon.")
            return
        self._open_page(pages.game)
        pages.game.play(spec)
        pages.game.opened()

    def close_game(self) -> None:
        """Go back from a game to the Taproom."""
        if self.game_open:
            self.open_taproom()

    @property
    def survey_open(self) -> bool:
        """Return whether the routine survey's page is showing."""
        return self.pages is not None and self.pages.survey_open

    def open_survey(self, key: str | None = None, *, first_run: bool = False) -> None:
        """Show the routine survey (just question ``key``, if given) in place of the panels.

        On a new profile (``first_run``) it can only be answered or skipped.
        """
        if self.pages is None:
            return
        self.pages.survey.start(key, first_run=first_run)
        self._open_page(self.pages.survey)

    def close_survey(self) -> None:
        """Go back from the routine survey to the Tavern's panels."""
        if self.survey_open:
            self.close_taproom()

    # ----- window state and closing (see ui_qt.main_window.frame) -----

    def changeEvent(self, event: QEvent) -> None:  # noqa: N802 - Qt's name
        """Go back to maximised if the window is restored to a smaller size."""
        super().changeEvent(event)
        keep_maximised(self, event)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt's name
        """Save the layout if it's unlocked, then close the profile's database."""
        self.set_unlocked(False)
        self.save_pending()
        self.phones.stop()  # before the database closes
        self._records.discard()
        self._mini.discard()
        self.day_watch.stop()
        self._holds.cancel_all()
        # Take the page (and every board, editor and their timers, the status
        # line's among them) down with the database, so nothing can fire later
        # and read a closed database.
        page = self.takeCentralWidget()
        if page is not None:
            retire(page)
        self.panels, self.pages, self.title_bar = None, None, None
        self.tavern_layout.forget()
        self.sounds.stop()
        self._book.close()
        super().closeEvent(event)
        self.closed.emit()
