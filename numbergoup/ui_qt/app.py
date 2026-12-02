"""The main window: header, character strip, the task and journal areas, status line.

The header has sound, volume and theme; the task boards (daily tasks, weekly
duties, challenges) use press-and-hold to complete, with rewards and a task
menu; beside them are the bullet journal and notes. It also opens the Records
window, the new-task dialog and Mini view.
"""

from __future__ import annotations

import contextlib
import re
import sqlite3
from collections.abc import Callable
from typing import Any, TypeVar

from PySide6.QtCore import QPoint, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QCloseEvent, QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from numbergoup.domain.categories import Category
from numbergoup.domain.constants import APP_NAME
from numbergoup.domain.errors import UserError
from numbergoup.domain.tasks import TaskState
from numbergoup.palette import DARK, LIGHT, Palette
from numbergoup.service.book import Book
from numbergoup.service.hub import TOPIC_JOURNAL_XP, TOPIC_NOTES, TOPIC_TASKS
from numbergoup.sync.session import SyncResult
from numbergoup.sound import MAX_VOLUME, VOLUME_STEP, SoundPlayer, clamp_volume
from numbergoup.ui_qt.character import CharacterStrip
from numbergoup.ui_qt.editors.journal_panel import JournalPanel
from numbergoup.ui_qt.editors.notes_panel import NotesPanel
from numbergoup.ui_qt.gallery.board import GalleryBoard
from numbergoup.ui_qt.gallery.challenges import ChallengeStrip
from numbergoup.ui_qt.hold import HoldController, HoldTarget
from numbergoup.ui_qt.link_window import LinkWindow
from numbergoup.ui_qt.mini import MiniWindow
from numbergoup.ui_qt.new_task_dialog import NewTaskDialog
from numbergoup.ui_qt.phone_link import PhoneLink
from numbergoup.ui_qt.records import RecordsWindow
from numbergoup.ui_qt.rewards import celebrate, float_awards
from numbergoup.ui_qt.task_menu import build_task_menu
from numbergoup.ui_qt.style import set_kind, stylesheet

T = TypeVar("T")
DAY_CHECK_MS = 30_000
DEFAULT_SIZE = QSize(1440, 900)
MIN_SIZE = QSize(1100, 680)

CELEBRATE_DELAY_MS = 250


def named(widget: QLabel, name: str) -> QLabel:
    """Give ``widget`` an object name for the stylesheet."""
    widget.setObjectName(name)
    return widget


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
        self.link_window: LinkWindow | None = None
        self._link = link(self) if link is not None else None
        self._journal_day = book.today()
        self._journal_tier_seen = book.journal.state().tier
        self._status: QLabel | None = None
        self._holds = HoldController(self, self.sounds, self.say, self._complete)

        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(MIN_SIZE)
        self._size_window()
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

    def _size_window(self) -> None:
        """Open at the saved size, or 1440x900, within 95% of the screen."""
        screen = QGuiApplication.primaryScreen().availableGeometry()
        saved = self._book.setting("window", None)
        size = QSize(DEFAULT_SIZE)
        if isinstance(saved, str) and re.fullmatch(r"\d{3,5}x\d{3,5}", saved):
            width, height = (int(part) for part in saved.split("x"))
            size = QSize(width, height)
        size = size.boundedTo(QSize(int(screen.width() * 0.95), int(screen.height() * 0.95)))
        self.resize(size)
        self.move(
            screen.x() + (screen.width() - size.width()) // 2,
            screen.y() + max((screen.height() - size.height()) // 3, 0),
        )

    def _build(self) -> None:
        """(Re)build everything in the current palette."""
        palette = self.colours
        page = QWidget()
        page.setObjectName("page")
        page.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        page.setStyleSheet(stylesheet(palette))
        outer = QVBoxLayout(page)
        outer.setContentsMargins(24, 14, 24, 10)
        outer.setSpacing(12)
        outer.addLayout(self._build_header(palette))
        self.strip = CharacterStrip(self)
        outer.addWidget(self.strip)

        body = QHBoxLayout()
        body.setSpacing(18)
        left, right = QVBoxLayout(), QVBoxLayout()
        for stack in (left, right):
            stack.setSpacing(14)
            body.addLayout(stack, 1)
        self.boards = [
            GalleryBoard(self, GalleryBoard.DAILY),
            GalleryBoard(self, GalleryBoard.DUTIES),
            ChallengeStrip(self),
        ]
        for board, stretch in zip(self.boards, (5, 4, 4), strict=True):
            left.addWidget(board, stretch)
        self.journal = JournalPanel(self, self._journal_day)
        self.notes = NotesPanel(self)
        right.addWidget(self.journal, 1)
        right.addWidget(self.notes, 1)
        outer.addLayout(body, 1)

        self._status = named(QLabel(""), "status")
        outer.addWidget(self._status)
        old = self.centralWidget()
        self.setCentralWidget(page)
        if old is not None:
            old.deleteLater()

    def _build_header(self, palette: Palette) -> QHBoxLayout:
        header = QHBoxLayout()
        header.setSpacing(8)
        title = named(QLabel(APP_NAME), "appTitle")
        header.addWidget(title)
        header.addSpacing(6)
        self._today = named(QLabel(""), "small")
        header.addWidget(self._today, alignment=Qt.AlignmentFlag.AlignBottom)
        header.addStretch(1)
        header.addWidget(self._button("◆  Records", self.open_records))
        if self._link is not None:
            header.addWidget(self._button("Link a phone", self.open_link))
        self._sound = self._button("", self._toggle_sound)
        header.addWidget(self._sound)
        self._volume = QSlider(Qt.Orientation.Horizontal)
        self._volume.setRange(0, MAX_VOLUME)
        self._volume.setSingleStep(VOLUME_STEP)
        self._volume.setPageStep(VOLUME_STEP * 2)
        self._volume.setFixedWidth(90)
        self._volume.setValue(self.sounds.volume)
        self._volume.setToolTip("Volume")
        self._volume.sliderReleased.connect(lambda: self._set_volume(self._volume.value()))
        self._volume.valueChanged.connect(self._volume_moved)
        header.addWidget(self._volume)
        header.addSpacing(4)
        dark = palette is DARK
        header.addWidget(
            self._button("☀  Light mode" if dark else "☾  Dark mode", self.toggle_theme)
        )
        mini = self._button("Mini view", self.open_mini, kind="primary")
        set_kind(mini, size="small")
        header.addWidget(mini)
        self._paint_sound()
        self._render_summary()
        return header

    def _button(self, text: str, command: Callable[[], object], kind: str = "ghost") -> QPushButton:
        button = QPushButton(text)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        set_kind(button, kind=kind)
        button.clicked.connect(lambda _checked=False: command())
        return button

    # ----- refreshing -----

    def _on_change(self, topic: str) -> None:
        if topic == TOPIC_TASKS:
            self.refresh(animate=True)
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
        self._refresh_windows()

    def _refresh_windows(self) -> None:
        if self.records is not None:
            self.records.refresh()
        if self.mini is not None:
            self.mini.refresh()

    def _render_summary(self) -> None:
        count, xp = self._book.tasks.today_summary()
        self._today.setText(
            f"{count} done today  ·  +{xp:,} XP" if count or xp else "Nothing done yet today"
        )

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

    def cancel_hold(self, target: HoldTarget) -> bool:
        """Stop charging ``target`` (a press that turned into a drag)."""
        return self._holds.cancel(target)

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
        self.call(self._book.set_setting, "theme", "light" if dark else "dark")
        self._build()
        if self.records is not None:
            self.records.rebuild()
        if self.link_window is not None:
            self.link_window.restyle()

    def _toggle_sound(self) -> None:
        on = self.sounds.enabled and self.sounds.volume > 0
        self.sounds.enabled = not on
        self.call(self._book.set_setting, "sound", self.sounds.enabled)
        if self.sounds.enabled and self.sounds.volume == 0:
            self.sounds.volume = MAX_VOLUME // 2
            self.call(self._book.set_setting, "sound.volume", self.sounds.volume)
            self._volume.setValue(self.sounds.volume)
        self._paint_sound()
        if self.sounds.enabled:
            self.sounds.play("complete")

    def _volume_moved(self, value: int) -> None:
        if not self._volume.isSliderDown():  # keys, wheel or a click on the track
            self._set_volume(value)

    def _set_volume(self, value: int) -> None:
        """Store the slider's volume; moving it also switches sound back on."""
        volume = clamp_volume(value)
        if volume != value:
            self._volume.blockSignals(True)
            self._volume.setValue(volume)
            self._volume.blockSignals(False)
        if volume == self.sounds.volume and self.sounds.enabled:
            return
        self.sounds.volume = volume
        self.call(self._book.set_setting, "sound.volume", volume)
        if volume > 0 and not self.sounds.enabled:
            self.sounds.enabled = True
            self.call(self._book.set_setting, "sound", True)
        self._paint_sound()
        self.say(f"Volume {volume}%")
        self.sounds.play("complete")

    def _paint_sound(self) -> None:
        on = self.sounds.enabled and self.sounds.volume > 0
        self._sound.setText("♪  Sound on" if on else "♪  Sound off")
        set_kind(self._sound, on=on)
        set_kind(self._volume, muted=not on)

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

    def open_mini(self) -> None:
        """Swap the full window for the small always-on-top one."""
        self.save_pending()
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
        self.show()
        self.raise_()
        self.refresh(animate=False)

    # ----- closing -----

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt's name
        """Remember the window size, then close the profile's database."""
        if not self.isMaximized():
            self.call(self._book.set_setting, "window", f"{self.width()}x{self.height()}")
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
            page.deleteLater()
        self.strip, self.journal, self.notes, self.boards = None, None, None, []
        self.sounds.stop()
        self._book.close()
        super().closeEvent(event)
        self.closed.emit()
