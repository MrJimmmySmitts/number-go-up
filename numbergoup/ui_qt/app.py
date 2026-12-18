"""The main window, The Town Square: title bar, the panels, status line. Opens maximised.

The title bar (:mod:`~numbergoup.ui_qt.square.title_bar`) has Records, Unlock Mode,
Settings (sound, volume, theme, linking a phone) and Mini view, and the coin. The panels
(the character strip, the Bounty Board, the journal, notes, Side Quests and the rest,
each at most once) sit in a grid laid out by the profile's saved
:class:`~numbergoup.square.layout.Layout`; Unlock Mode moves, resizes, takes away and
puts back them. The Bounty Board uses press-and-hold to complete, with
rewards and a task menu. It also opens the Records window, the new-task dialog and Mini
view. A game's page takes the panels' place until Back or Esc, and so does the routine
survey (a new profile opens on it, and the spotlight tour follows it).

Each concern lives in its own module under :mod:`numbergoup.ui_qt.main_window`.
What other components may call on the window (``ui_qt.host``) comes from its
parts: :class:`~numbergoup.ui_qt.main_window.refreshing.Refreshing`,
:class:`~numbergoup.ui_qt.main_window.unlocking.Unlocking`,
:class:`~numbergoup.ui_qt.main_window.navigation.PageNavigation`,
:class:`~numbergoup.ui_qt.main_window.task_actions.TaskActions`,
:class:`~numbergoup.ui_qt.main_window.side_windows.SideWindows` and
:class:`~numbergoup.ui_qt.main_window.touring.Touring` (the spotlight tour). This window builds
the rest, wires them together, and closes the profile with itself.
"""

from __future__ import annotations

import contextlib
import sqlite3
from collections.abc import Callable
from typing import Any, TypeVar

from PySide6.QtCore import Signal
from PySide6.QtGui import QCloseEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import QMainWindow, QWidget
from shiboken6 import isValid
from sketchkit.palette import Palette

from numbergoup.domain.constants import APP_NAME
from numbergoup.domain.usage import VISITS
from numbergoup.music import DEFAULT_MUSIC_VOLUME, MusicPlayer
from numbergoup.palette import (
    BACKGROUND_SETTING,
    HIGHLIGHT_SETTING,
    Background,
    Highlight,
    background_named,
    highlight_named,
    theme,
)
from numbergoup.service.book import Book
from numbergoup.sound import MAX_VOLUME, SoundPlayer
from numbergoup.sound.packs import PACK_SETTING, usable
from numbergoup.ui_qt import motion, tips
from numbergoup.ui_qt.hold import HoldController
from numbergoup.ui_qt.licence.dialog import LicenceDialog
from numbergoup.ui_qt.main_window.counting import UsageCounter
from numbergoup.ui_qt.main_window.days import DayWatch, JournalTierWatch
from numbergoup.ui_qt.main_window.frame import retire, styled_page
from numbergoup.ui_qt.main_window.layout import SquareLayout
from numbergoup.ui_qt.main_window.navigation import PageNavigation
from numbergoup.ui_qt.main_window.pages import SquarePages
from numbergoup.ui_qt.main_window.panels import SquarePanels
from numbergoup.ui_qt.main_window.phones import Phones
from numbergoup.ui_qt.main_window.refreshing import Refreshing
from numbergoup.ui_qt.main_window.side_windows import SideWindows
from numbergoup.ui_qt.main_window.status import StatusLine, run_reporting
from numbergoup.ui_qt.main_window.task_actions import TaskActions
from numbergoup.ui_qt.main_window.touring import Touring
from numbergoup.ui_qt.main_window.unlocking import Unlocking
from numbergoup.ui_qt.main_window.window_slot import WindowSlot
from numbergoup.ui_qt.motion import stored_level
from numbergoup.ui_qt.phone_link import PhoneLink
from numbergoup.ui_qt.rewards import reward
from numbergoup.ui_qt.square.music_controls import MUSIC_SETTING, MUSIC_VOLUME_SETTING
from numbergoup.ui_qt.square.title_bar import TitleBar
from numbergoup.ui_qt.transitions import fade_out, stagger_in
from numbergoup.ui_qt.windows.mini import MiniWindow
from numbergoup.ui_qt.windows.records import RecordsWindow
from numbergoup.ui_qt.windows.theme_dialog import ThemeDialog

T = TypeVar("T")


class MainWindow(
    Refreshing, Unlocking, PageNavigation, TaskActions, SideWindows, Touring, QMainWindow
):
    """The full window for one open profile."""

    closed = Signal()
    """Emitted after the window closes (and its database is closed)."""
    lock_requested = Signal()
    """Emitted when Lock profile is chosen: the session closes the window and shows the login."""

    def __init__(
        self, book: Book, link: Callable[[MainWindow], PhoneLink | None] | None = None
    ) -> None:
        """Build the window around ``book``.

        ``link`` makes the profile's :class:`PhoneLink` for this window; without
        one there's no "Link a phone" (an unencrypted profile can't be linked).
        """
        super().__init__()
        self._book = book
        self._fading_out = False
        self.sounds = SoundPlayer(
            book.data_folder / "sounds",
            bool(book.setting("sound", True)),
            book.setting("sound.volume", MAX_VOLUME),
        )
        self.sounds.pack = usable(
            book.setting(PACK_SETTING, None), book.progress.character().level
        )
        self.music = MusicPlayer(
            bool(book.setting(MUSIC_SETTING, True)),
            book.setting(MUSIC_VOLUME_SETTING, DEFAULT_MUSIC_VOLUME),
        )
        self.music.start()  # the town theme, quietly, while the profile is open
        self.day_watch = DayWatch(self, book, self._new_day)
        self.panels: SquarePanels | None = None
        self.pages: SquarePages | None = None
        self.title_bar: TitleBar | None = None
        self.square_layout = SquareLayout(book, self)
        self._records: WindowSlot[RecordsWindow] = WindowSlot(lambda: RecordsWindow(self))
        self._mini: WindowSlot[MiniWindow] = WindowSlot(lambda: MiniWindow(self))
        self.phones = Phones(link(self) if link is not None else None, self)
        self._journal_day = book.today()
        self._journal_tier = JournalTierWatch(book)
        self._status: StatusLine | None = None
        self._holds = HoldController(self, self.sounds, self.say, self._complete)

        self.setWindowTitle(f"{APP_NAME} · The Town Square")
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
        self._counter = UsageCounter(
            self,
            book.usage,
            lambda page, at, won: reward(page, at, won, self.colours, self.sounds),
            book.secrets.discover,
        )
        self._counter.start()
        book.subscribe(lambda _topic: self._counter.changed())
        if self.pages is not None:
            self.pages.currentChanged.connect(lambda _index: self._counter.count(VISITS))

    # ----- what components may use (see ui_qt.host) -----

    @property
    def book(self) -> Book:
        """Return the open profile's services."""
        return self._book

    @property
    def colours(self) -> Palette:
        """Return the current palette."""
        background = background_named(self._book.setting(BACKGROUND_SETTING, ""))
        return theme(background, highlight_named(self._book.setting(HIGHLIGHT_SETTING, "")))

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
        """Show ``message`` in the status line for a few seconds.

        Dropped once the line is gone: a card can outlive the page it was on and still
        be hovered.
        """
        if self._status is not None and isValid(self._status):
            self._status.show_message(message, error=error, seconds=seconds)

    def call(self, operation: Callable[..., T], *args: Any) -> T | None:
        """Run a data operation, reporting problems in the status line.

        Returns the operation's result, or ``None`` if it failed. Operations that
        return nothing give back ``True`` on success.
        """
        return run_reporting(
            self.say, operation, *args, refused=lambda: self.sounds.play("refused")
        )

    # ----- building (see ui_qt.main_window.panels and .pages) -----

    def _build(self) -> None:
        """(Re)build everything in the current palette, at the stored Animations level."""
        motion.set_level(stored_level(self._book))
        tips.set_level(tips.stored_level(self._book))
        palette = self.colours
        page, column = styled_page(palette)
        self.title_bar = TitleBar(self)
        column.addWidget(self.title_bar)
        layout = self.square_layout
        self.panels = SquarePanels(self, self._journal_day, layout.size_choices, palette)
        self.square_layout.arrange(self.panels.grid)
        self.pages = SquarePages(self, self.panels.grid)
        column.addWidget(self.pages, 1)
        self._status = StatusLine()
        column.addWidget(self._status)
        old = self.takeCentralWidget()
        self.setCentralWidget(page)
        if old is not None:
            retire(old)
        else:  # the profile has just opened: its panels come in one after another
            stagger_in(list(self.panels.grid.slots.values()))
        self._render_summary()
        self._refresh_quests()

    # ----- the full version -----

    def open_licence(self) -> None:
        """Show the Full version window (a licence key is pasted there)."""
        LicenceDialog(self).exec()

    def lock_profile(self) -> None:
        """Save what's typed, then ask the session to lock the profile (``lock_requested``)."""
        self.save_pending()
        self.lock_requested.emit()

    # ----- the theme -----

    def open_theme(self) -> None:
        """Show the Theme window (the background and the highlight)."""
        ThemeDialog(self).exec()

    def set_theme(self, background: Background, highlight: Highlight) -> None:
        """Show ``background`` lit by ``highlight``, rebuilding the window."""
        self.save_pending()
        self.set_unlocked(False)
        self.call(self._book.set_setting, BACKGROUND_SETTING, background.value)
        self.call(self._book.set_setting, HIGHLIGHT_SETTING, highlight.value)
        self._build()
        if self._book.routine.due:
            self.open_survey(first_run=True)
        if self.records is not None:
            self.records.rebuild()
        self.phones.restyle()

    # ----- window state and closing (see ui_qt.main_window.frame) -----

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt's name
        """Save the layout if it's unlocked, then close the profile's database.

        When the person closes the window themselves it fades out first (the app
        closing it, to lock or switch profile, doesn't wait).
        """
        if event.spontaneous() and not self._fading_out and self.isVisible():
            self._fading_out = fade_out(self, self.close)
            if self._fading_out:
                event.ignore()
                return
        if self.pages is not None:
            self.pages.show_panels()  # (a game left: its clock stops, a vault waiting is kept)
        self.set_unlocked(False)
        self.save_pending()
        self.save_place()
        self.music.stop()
        self.phones.stop()  # before the database closes
        self._counter.stop()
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
        self.square_layout.forget()
        self.sounds.stop()
        self._book.close()
        super().closeEvent(event)
        self.closed.emit()
