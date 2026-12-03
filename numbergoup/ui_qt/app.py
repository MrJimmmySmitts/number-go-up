"""The main window, The Tavern: title bar, the panels, status line. Opens maximised.

The title bar (:mod:`~numbergoup.ui_qt.tavern.title_bar`) has Records, Unlock
Mode, Settings (sound, volume, theme, linking a phone) and Mini view. The panels
(the character strip, the Taproom, daily tasks, weekly duties, challenges,
the bullet journal and notes) sit in a grid laid out by the profile's saved
:class:`~numbergoup.tavern.Layout`; Unlock Mode moves and resizes them. The task
panels use press-and-hold to complete, with rewards and a task menu. It also
opens the Records window, the new-task dialog and Mini view. The Taproom's
full page takes the panels' place until Back or Esc.
"""

from __future__ import annotations

import contextlib
import sqlite3
from collections.abc import Callable
from typing import Any, TypeVar

from PySide6.QtCore import QEvent, QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QCloseEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QMainWindow,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from numbergoup.domain.categories import Category
from numbergoup.domain.constants import APP_NAME
from numbergoup.domain.errors import UserError
from numbergoup.domain.tasks import TaskState
from numbergoup.palette import DARK, LIGHT, Palette
from numbergoup.service.book import Book
from numbergoup.service.hub import TOPIC_JOURNAL_XP, TOPIC_NOTES, TOPIC_TAPROOM, TOPIC_TASKS
from numbergoup.sound import MAX_VOLUME, SoundPlayer
from numbergoup.sync.session import SyncResult
from numbergoup.tavern import Layout, PanelKind, Size, parse
from numbergoup.ui_qt.character import CharacterStrip
from numbergoup.ui_qt.editors.journal_panel import JournalPanel
from numbergoup.ui_qt.editors.notes_panel import NotesPanel
from numbergoup.ui_qt.gallery.board import GalleryBoard
from numbergoup.ui_qt.gallery.challenges import ChallengeStrip
from numbergoup.ui_qt.games.adventurers.page import AdventurersPage
from numbergoup.ui_qt.games.forge.page import ForgePage
from numbergoup.ui_qt.games.garden.page import GardenPage
from numbergoup.ui_qt.games.hearth.page import HearthPage
from numbergoup.ui_qt.games.library.page import LibraryPage
from numbergoup.ui_qt.games.observatory.page import ObservatoryPage
from numbergoup.ui_qt.games.taproom.page import TaproomPage
from numbergoup.ui_qt.games.taproom.panel import TaproomPanel
from numbergoup.ui_qt.hold import HoldController, HoldTarget
from numbergoup.ui_qt.phone_link import PhoneLink
from numbergoup.ui_qt.rewards import celebrate, float_awards
from numbergoup.ui_qt.style import set_kind, stylesheet
from numbergoup.ui_qt.task_menu import build_task_menu
from numbergoup.ui_qt.tavern.arranger import Arranger
from numbergoup.ui_qt.tavern.grid import TavernGrid, TavernView
from numbergoup.ui_qt.tavern.slot import PanelSlot
from numbergoup.ui_qt.tavern.title_bar import TitleBar
from numbergoup.ui_qt.windows.link_window import LinkWindow
from numbergoup.ui_qt.windows.mini import MiniWindow
from numbergoup.ui_qt.windows.new_task_dialog import NewTaskDialog
from numbergoup.ui_qt.windows.records import RecordsWindow

T = TypeVar("T")
DAY_CHECK_MS = 30_000
LAYOUT_SETTING = "tavern.layout"
UNLOCK_HINT = (
    "Unlock Mode: drag a panel to move it (onto another to swap them; anything in the way"
    " moves down); drag its corner or pick a size to resize it. Lock the layout when done."
)

CELEBRATE_DELAY_MS = 250


def named(widget: QLabel, name: str) -> QLabel:
    """Give ``widget`` an object name for the stylesheet."""
    widget.setObjectName(name)
    return widget


def _retire(page: QWidget) -> None:
    """Delete a page that's been taken down, stopping its timers first.

    Deleting waits for the event loop, and until then a timer could still fire
    and reach for a closed database or a rebuilt window.
    """
    for timer in page.findChildren(QTimer):
        timer.stop()
    page.deleteLater()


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
        self._known_today = book.today()
        self._status_timer = QTimer(self)  # owned by the window: never outlives it
        self._status_timer.setSingleShot(True)
        self._status_timer.timeout.connect(lambda: self.say(""))
        self._day_timer = QTimer(self)
        self._day_timer.timeout.connect(self._check_day)
        self._day_timer.start(DAY_CHECK_MS)
        self.strip: CharacterStrip | None = None
        self.boards: list[GalleryBoard | ChallengeStrip] = []
        self.journal: JournalPanel | None = None
        self.records: RecordsWindow | None = None
        self.mini: MiniWindow | None = None
        self.notes: NotesPanel | None = None
        self.taproom: TaproomPanel | None = None
        self.taproom_page: TaproomPage | None = None
        self.garden_page: GardenPage | None = None
        self.forge_page: ForgePage | None = None
        self.library_page: LibraryPage | None = None
        self.observatory_page: ObservatoryPage | None = None
        self.adventurers_page: AdventurersPage | None = None
        self.hearth_page: HearthPage | None = None
        self._pages: QStackedWidget | None = None
        self.title_bar: TitleBar | None = None
        self.grid: TavernGrid | None = None
        self._arranger: Arranger | None = None
        self._layout: Layout = parse(book.setting(LAYOUT_SETTING, ""))
        self.link_window: LinkWindow | None = None
        self._link = link(self) if link is not None else None
        self._journal_day = book.today()
        self._journal_tier_seen = book.journal.state().tier
        self._status: QLabel | None = None
        self._holds = HoldController(self, self.sounds, self.say, self._complete)

        self.setWindowTitle(f"{APP_NAME} · The Tavern")
        book.subscribe(self._on_change)
        self._build()
        QShortcut(QKeySequence.StandardKey.Save, self, self._save_note)
        with contextlib.suppress(OSError, sqlite3.Error):
            book.back_up()
        if book.notice:
            self.say(book.notice, seconds=20)
        self._start_link()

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
        if self._link is None:
            raise UserError("This profile can't be linked to a phone.")
        return self._link

    @property
    def can_link(self) -> bool:
        """Return whether this profile can be linked to a phone."""
        return self._link is not None

    def dialog_parent(self) -> QWidget:
        """Return the window dialogs should sit over."""
        return self

    def say(self, message: str, *, error: bool = False, seconds: int = 6) -> None:
        """Show ``message`` in the status line for a few seconds."""
        if self._status is None:
            return
        self._status.setText(message)
        set_kind(self._status, error=error)
        if message:
            self._status_timer.start(seconds * 1000)

    def call(self, operation: Callable[..., T], *args: Any) -> T | None:
        """Run a data operation, reporting problems in the status line.

        Returns the operation's result, or ``None`` if it failed. Operations that
        return nothing give back ``True`` on success.
        """
        try:
            result = operation(*args)
        except UserError as error:
            self.say(str(error), error=True)
            QApplication.beep()
            return None
        except (OSError, sqlite3.Error) as error:
            self.say(f"Couldn't save that: {error}", error=True)
            QApplication.beep()
            return None
        return True if result is None else result  # type: ignore[return-value]

    # ----- building -----

    def _build(self) -> None:
        """(Re)build everything in the current palette."""
        palette = self.colours
        page = QWidget()
        page.setObjectName("page")
        page.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        page.setStyleSheet(stylesheet(palette))
        outer = QVBoxLayout(page)
        outer.setContentsMargins(24, 16, 24, 8)
        outer.setSpacing(14)
        self.title_bar = TitleBar(self)
        outer.addWidget(self.title_bar)

        self.strip = CharacterStrip(self)
        self.boards = [
            GalleryBoard(self, GalleryBoard.DAILY),
            GalleryBoard(self, GalleryBoard.DUTIES),
            ChallengeStrip(self),
        ]
        self.journal = JournalPanel(self, self._journal_day)
        self.notes = NotesPanel(self)
        self.taproom = TaproomPanel(self)
        panels: dict[PanelKind, QWidget] = {
            PanelKind.STATS: self.strip,
            PanelKind.TAPROOM: self.taproom,
            PanelKind.DAILY: self.boards[0],
            PanelKind.DUTIES: self.boards[1],
            PanelKind.CHALLENGES: self.boards[2],
            PanelKind.JOURNAL: self.journal,
            PanelKind.NOTES: self.notes,
        }
        self.grid = TavernGrid(
            (
                PanelSlot(kind, panel, self._size_choices, palette)
                for kind, panel in panels.items()
            ),
            palette,
        )
        self._arranger = Arranger(
            self.grid, self._layout, save=self._save_layout, refuse=self._refuse_layout
        )
        self._pages = QStackedWidget()
        self._pages.addWidget(TavernView(self.grid))
        self.taproom_page = TaproomPage(self)
        self._pages.addWidget(self.taproom_page)
        self.garden_page = GardenPage(self)
        self._pages.addWidget(self.garden_page)
        self.forge_page = ForgePage(self)
        self._pages.addWidget(self.forge_page)
        self.library_page = LibraryPage(self)
        self._pages.addWidget(self.library_page)
        self.observatory_page = ObservatoryPage(self)
        self._pages.addWidget(self.observatory_page)
        self.adventurers_page = AdventurersPage(self)
        self._pages.addWidget(self.adventurers_page)
        self.hearth_page = HearthPage(self)
        self._pages.addWidget(self.hearth_page)
        outer.addWidget(self._pages, 1)

        self._status = named(QLabel(""), "status")
        outer.addWidget(self._status)
        old = self.takeCentralWidget()
        self.setCentralWidget(page)
        if old is not None:
            _retire(old)
        self._render_summary()

    # ----- The Tavern's layout (see ui_qt.tavern) -----

    @property
    def unlocked(self) -> bool:
        """Return whether Unlock Mode is on."""
        return self._arranger is not None and self._arranger.unlocked

    def set_unlocked(self, on: bool) -> None:
        """Turn Unlock Mode on (panels can be moved and resized) or off (saving the layout)."""
        if self._arranger is None or on == self.unlocked:
            return
        if on:
            self.save_pending()
            self.close_taproom()  # Unlock Mode arranges the panels, so show them
        self._arranger.set_unlocked(on)
        if self.title_bar is not None:
            self.title_bar.show_unlocked(on)
        self.say(UNLOCK_HINT if on else "Layout saved.", seconds=30 if on else 4)

    def reset_layout(self) -> None:
        """Put the panels back where a new profile has them."""
        if self._arranger is not None:
            self._arranger.reset()

    @property
    def layout_shown(self) -> Layout:
        """Return the Tavern's current layout."""
        return self._arranger.layout if self._arranger is not None else self._layout

    def _size_choices(self, kind: PanelKind) -> list[tuple[Size, bool]]:
        return self._arranger.size_choices(kind) if self._arranger is not None else []

    def _save_layout(self, layout: Layout) -> None:
        self._layout = layout
        self.call(self._book.set_setting, LAYOUT_SETTING, layout.to_text())

    def _refuse_layout(self, reason: str) -> None:
        self.say(reason, error=True)
        QApplication.beep()

    # ----- refreshing -----

    def _on_change(self, topic: str) -> None:
        if topic == TOPIC_TASKS:
            self.refresh(animate=True)
        elif topic == TOPIC_TAPROOM:
            self._refresh_taproom()
        elif topic == TOPIC_JOURNAL_XP:
            self._journal_changed()
        elif topic == TOPIC_NOTES and self.notes is not None:
            self.notes.refresh_list()

    def _journal_changed(self) -> None:
        """Light refresh after bullets change; reward the journal reaching a rarer tier."""
        if self.strip is not None:
            self.strip.refresh(animate=True)
        self._render_summary()
        if self.journal is not None:
            self.journal.update_count()
        self._refresh_windows()
        latest = self._book.journal.last_outcome
        if latest is None:
            return
        state, outcome = latest
        if state.day != self._book.today():
            return
        seen = self._journal_tier_seen
        self._journal_tier_seen = state.tier
        if state.tier is not None and (seen is None or state.tier.rank > seen.rank):
            page = self.centralWidget()
            if page is not None and self.journal is not None:
                pill = self.journal.tier_pill
                origin = pill.mapTo(page, QPoint(0, pill.height() + 4))
                self.sounds.play("level_up" if outcome.celebrated else "complete")
                float_awards(page, origin, outcome, self.colours)
                if outcome.celebrated:
                    celebrate(page, outcome, self.colours)
            self.say(f"Journal reached {state.tier.label} today.")

    def _save_note(self) -> None:
        if self.notes is not None:
            self.notes.save()

    def save_pending(self) -> None:
        """Save journal bullets and any unsaved note now."""
        if self.journal is not None:
            self.journal.flush()
            self._journal_day = self.journal.day
        if self.notes is not None:
            self.notes.save_if_needed()

    def refresh(self, *, animate: bool = True) -> None:
        """Redraw everything that depends on logged tasks and XP."""
        if self.strip is not None:
            self.strip.refresh(animate=animate)
        self._render_summary()
        for board in self.boards:
            board.refresh()
        self._refresh_taproom()
        self._refresh_windows()

    def _refresh_taproom(self) -> None:
        """Show the latest coin (tasks earn it) and takings."""
        if self.taproom is not None:
            self.taproom.refresh()
        if self.taproom_open and self.taproom_page is not None:
            self.taproom_page.refresh()
        if self.garden_open and self.garden_page is not None:
            self.garden_page.refresh()
        if self.forge_open and self.forge_page is not None:
            self.forge_page.refresh()
        if self.library_open and self.library_page is not None:
            self.library_page.refresh()
        if self.observatory_open and self.observatory_page is not None:
            self.observatory_page.refresh()
        if self.adventurers_open and self.adventurers_page is not None:
            self.adventurers_page.refresh()
        if self.hearth_open and self.hearth_page is not None:
            self.hearth_page.refresh()

    def _refresh_windows(self) -> None:
        if self.records is not None:
            self.records.refresh()
        if self.mini is not None:
            self.mini.refresh()

    def _render_summary(self) -> None:
        if self.title_bar is None:
            return
        count, xp = self._book.tasks.today_summary()
        done = f"{count} done today  ·  +{xp:,} XP" if count or xp else "Nothing done yet today"
        day = self._book.today()
        self.title_bar.set_info(f"{day:%A} {day.day} {day:%B}  ·  {done}")

    def _check_day(self) -> None:
        """Roll over at midnight."""
        today = self._book.today()
        if today != self._known_today:
            if self.journal is not None and self.journal.day == self._known_today:
                self.journal.show_day(today)
            self._known_today = today
            self._journal_tier_seen = self._book.journal.state().tier
            with contextlib.suppress(OSError, sqlite3.Error):
                self._book.back_up()
            self.refresh(animate=False)

    # ----- press and hold to complete (see ui_qt.hold) -----

    def begin_hold(self, target: HoldTarget) -> None:
        """Start charging a task; it completes if held until the ring is full."""
        self._holds.begin(target)

    def end_hold(self, target: HoldTarget, *, quiet: bool = False) -> None:
        """Cancel the charge if the task was let go of too soon."""
        self._holds.end(target, quiet=quiet)

    def _complete(self, target: HoldTarget) -> None:
        """Log the held task and show what it earned."""
        page = self.centralWidget()
        if page is None:
            return
        origin = target.orb.mapTo(page, QPoint(target.orb.width() + 6, -2))
        outcome = self.call(self._book.tasks.log, target.task.id)
        if outcome is None:
            self.refresh()  # it failed: put the card back as it was
            return
        self.sounds.play("level_up" if outcome.celebrated else "complete")
        float_awards(page, origin, outcome, self.colours)
        if outcome.celebrated:
            QTimer.singleShot(
                CELEBRATE_DELAY_MS, page, lambda: celebrate(page, outcome, self.colours)
            )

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

    # ----- header actions -----

    def toggle_theme(self) -> None:
        """Switch between light and dark, rebuilding the window."""
        dark = self.colours is DARK
        self.save_pending()
        self.set_unlocked(False)
        self.call(self._book.set_setting, "theme", "light" if dark else "dark")
        self._layout = self.layout_shown
        self._build()
        if self.records is not None:
            self.records.rebuild()
        if self.link_window is not None:
            self.link_window.restyle()

    def open_records(self) -> None:
        """Show the Records window."""
        if self.records is None:
            self.records = RecordsWindow(self)
        self.records.show()
        self.records.raise_()
        self.records.activateWindow()

    def close_records(self) -> None:
        """Forget the Records window once it has closed."""
        records, self.records = self.records, None
        if records is not None:
            records.deleteLater()

    # ----- phones (see ui_qt.phone_link) -----

    def _start_link(self) -> None:
        """Listen for phones straight away if this profile already has some."""
        link = self._link
        if link is None:
            return
        link.synced.connect(self._on_synced)
        link.failed.connect(self._on_sync_failed)
        if link.devices():
            try:
                link.start()
            except OSError as error:
                self.say(f"Phones can't sync: this computer couldn't listen for them ({error}).")

    def _on_synced(self, result: SyncResult) -> None:
        name = result.peer_name or "your phone"
        if not (result.received or result.sent):
            self.say(f"Synced with {name}: nothing new.")
            return
        message = f"Synced with {name}: {result.received} in, {result.sent} out."
        if result.rejected:
            message += f" {result.rejected} couldn't be used."
        self.say(message)

    def _on_sync_failed(self, reason: str) -> None:
        if self.link_window is None:  # the window shows its own
            self.say(f"A phone couldn't sync: {reason}", error=True)

    def open_link(self) -> None:
        """Show the "Link a phone" window."""
        if self._link is None:
            return
        if self.link_window is None:
            self.link_window = LinkWindow(self)
        self.link_window.show()
        self.link_window.raise_()
        self.link_window.activateWindow()

    def close_link(self) -> None:
        """Forget the "Link a phone" window once it has closed."""
        window, self.link_window = self.link_window, None
        if window is not None:
            window.deleteLater()

    # ----- the Taproom and its games, each a page in the panels' place (see ui_qt.games) -----

    def _showing(self, page: QWidget | None) -> bool:
        return self._pages is not None and page is not None and self._pages.currentWidget() is page

    def _open_page(
        self,
        page: (
            TaproomPage
            | GardenPage
            | ForgePage
            | LibraryPage
            | ObservatoryPage
            | AdventurersPage
            | HearthPage
            | None
        ),
    ) -> None:
        """Show ``page`` in place of the panels."""
        if self._pages is None or page is None:
            return
        self.save_pending()
        self.set_unlocked(False)
        self._pages.setCurrentWidget(page)
        page.opened()

    @property
    def taproom_open(self) -> bool:
        """Return whether the Taproom's page is showing in place of the panels."""
        return self._showing(self.taproom_page)

    def open_taproom(self) -> None:
        """Show the full Taproom page in place of the Tavern's panels."""
        self._open_page(self.taproom_page)

    def close_taproom(self) -> None:
        """Go back from the Taproom (or one of its games) to the Tavern's panels."""
        if self._pages is not None and self._pages.currentIndex() != 0:
            self._pages.setCurrentIndex(0)
            self._refresh_taproom()

    @property
    def garden_open(self) -> bool:
        """Return whether the Garden's page is showing."""
        return self._showing(self.garden_page)

    def open_garden(self) -> None:
        """Show the Garden's page."""
        self._open_page(self.garden_page)

    def close_garden(self) -> None:
        """Go back from the Garden to the Taproom."""
        if self.garden_open:
            self.open_taproom()

    @property
    def forge_open(self) -> bool:
        """Return whether the Forge's page is showing."""
        return self._showing(self.forge_page)

    def open_forge(self) -> None:
        """Show the Forge's page."""
        self._open_page(self.forge_page)

    def close_forge(self) -> None:
        """Go back from the Forge to the Taproom."""
        if self.forge_open:
            self.open_taproom()

    @property
    def library_open(self) -> bool:
        """Return whether the Library's page is showing."""
        return self._showing(self.library_page)

    def open_library(self) -> None:
        """Show the Library's page."""
        self._open_page(self.library_page)

    def close_library(self) -> None:
        """Go back from the Library to the Taproom."""
        if self.library_open:
            self.open_taproom()

    @property
    def observatory_open(self) -> bool:
        """Return whether the Observatory's page is showing."""
        return self._showing(self.observatory_page)

    def open_observatory(self) -> None:
        """Show the Observatory's page."""
        self._open_page(self.observatory_page)

    def close_observatory(self) -> None:
        """Go back from the Observatory to the Taproom."""
        if self.observatory_open:
            self.open_taproom()

    @property
    def adventurers_open(self) -> bool:
        """Return whether the Adventurers' board's page is showing."""
        return self._showing(self.adventurers_page)

    def open_adventurers(self) -> None:
        """Show the Adventurers' board's page."""
        self._open_page(self.adventurers_page)

    def close_adventurers(self) -> None:
        """Go back from the Adventurers' board to the Taproom."""
        if self.adventurers_open:
            self.open_taproom()

    @property
    def hearth_open(self) -> bool:
        """Return whether the hearth fire's page is showing."""
        return self._showing(self.hearth_page)

    def open_hearth(self) -> None:
        """Show the hearth fire's page."""
        self._open_page(self.hearth_page)

    def close_hearth(self) -> None:
        """Go back from the hearth fire to the Taproom."""
        if self.hearth_open:
            self.open_taproom()

    def open_mini(self) -> None:
        """Swap the full window for the small always-on-top one."""
        self.save_pending()
        self.set_unlocked(False)
        if self.mini is None:
            self.mini = MiniWindow(self)
        self.hide()
        self.mini.show()
        self.mini.place_in_corner()
        self.mini.raise_()

    def close_mini(self) -> None:
        """Close the small window and bring back the full one."""
        mini, self.mini = self.mini, None
        if mini is not None:
            self.call(self._book.set_setting, "mini.size", mini.size_text())
            mini.hide()
            mini.deleteLater()
        self.showMaximized()
        self.raise_()
        self.refresh(animate=False)

    # ----- the window stays maximised -----

    def changeEvent(self, event: QEvent) -> None:  # noqa: N802 - Qt's name
        """Go back to maximised if the window is restored to a smaller size."""
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange and self.isVisible():
            big = (
                Qt.WindowState.WindowMaximized
                | Qt.WindowState.WindowMinimized
                | Qt.WindowState.WindowFullScreen
            )
            if not self.windowState() & big:
                QTimer.singleShot(0, self, self.showMaximized)

    # ----- closing -----

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt's name
        """Save the layout if it's unlocked, then close the profile's database."""
        self.set_unlocked(False)
        self.save_pending()
        if self.link_window is not None:
            self.link_window.close()
        if self._link is not None:
            self._link.stop()  # before the database closes
        for window in (self.records, self.mini):
            if window is not None:
                window.hide()
                window.deleteLater()
        self.records = self.mini = None
        self._day_timer.stop()
        self._status_timer.stop()
        self._holds.cancel_all()
        # Take the page (and every board, editor and their timers) down with the
        # database, so nothing can fire later and read a closed database.
        page = self.takeCentralWidget()
        if page is not None:
            _retire(page)
        self.strip, self.journal, self.notes, self.boards = None, None, None, []
        self.title_bar, self.grid, self._arranger = None, None, None
        self.sounds.stop()
        self._book.close()
        super().closeEvent(event)
        self.closed.emit()
