"""The main window in Qt: header, character strip, the task and journal areas, status line.

Being ported from the Tk ``ui.app`` piece by piece. So far: the header (with
sound, volume and theme), the character strip and the status line. The task
boards, journal, notes, records and mini view show placeholders until ported.
"""

from __future__ import annotations

import contextlib
import re
import sqlite3
from collections.abc import Callable
from typing import Any, TypeVar

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QCloseEvent, QGuiApplication
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from numbergoup.domain.constants import APP_NAME
from numbergoup.domain.errors import UserError
from numbergoup.palette import DARK, LIGHT, Palette
from numbergoup.service.book import Book
from numbergoup.service.hub import TOPIC_JOURNAL_XP, TOPIC_TASKS
from numbergoup.sound import MAX_VOLUME, VOLUME_STEP, SoundPlayer, clamp_volume
from numbergoup.ui_qt.character import CharacterStrip
from numbergoup.ui_qt.style import set_kind, stylesheet

T = TypeVar("T")
DAY_CHECK_MS = 30_000
DEFAULT_SIZE = QSize(1440, 900)
MIN_SIZE = QSize(1100, 680)

# Areas still to port from the Tk UI: (name, heading, column, stretch).
PLACEHOLDERS = (
    ("daily", "Daily tasks", 0, 5),
    ("duties", "Weekly duties", 0, 4),
    ("challenges", "Challenges", 0, 4),
    ("journal", "Bullet journal", 1, 1),
    ("notes", "Notes", 1, 1),
)
NOT_YET = "Coming soon in the Qt version. The Tk app still has it."


def named(widget: QLabel, name: str) -> QLabel:
    """Give ``widget`` an object name for the stylesheet."""
    widget.setObjectName(name)
    return widget


class MainWindow(QMainWindow):
    """The full window for one open profile."""

    closed = Signal()
    """Emitted after the window closes (and its database is closed)."""

    def __init__(self, book: Book) -> None:
        """Build the window around ``book``."""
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
        self._status: QLabel | None = None

        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(MIN_SIZE)
        self._size_window()
        book.subscribe(self._on_change)
        self._build()
        with contextlib.suppress(OSError, sqlite3.Error):
            book.back_up()
        if book.notice:
            self.say(book.notice, seconds=20)

    # ----- what components may use (see ui_qt.host) -----

    @property
    def book(self) -> Book:
        """Return the open profile's services."""
        return self._book

    @property
    def colours(self) -> Palette:
        """Return the current palette."""
        return DARK if self._book.setting("theme", "light") == "dark" else LIGHT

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
        columns = [QVBoxLayout(), QVBoxLayout()]
        for stack in columns:
            stack.setSpacing(14)
            body.addLayout(stack, 1)
        for name, heading, column, stretch in PLACEHOLDERS:
            columns[column].addWidget(self._placeholder(name, heading), stretch)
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

    def _placeholder(self, name: str, heading: str) -> QFrame:
        card = QFrame()
        card.setObjectName("card")
        box = QVBoxLayout(card)
        box.setContentsMargins(18, 12, 18, 12)
        box.addWidget(named(QLabel(heading), "heading"))
        box.addWidget(named(QLabel(NOT_YET), "faint"))
        box.addStretch(1)
        card.setProperty("area", name)
        return card

    # ----- refreshing -----

    def _on_change(self, topic: str) -> None:
        if topic in (TOPIC_TASKS, TOPIC_JOURNAL_XP):
            self.refresh(animate=True)

    def refresh(self, *, animate: bool = True) -> None:
        """Redraw everything that depends on logged tasks and XP."""
        if self.strip is not None:
            self.strip.refresh(animate=animate)
        self._render_summary()

    def _render_summary(self) -> None:
        count, xp = self._book.tasks.today_summary()
        self._today.setText(
            f"{count} done today  ·  +{xp:,} XP" if count or xp else "Nothing done yet today"
        )

    def _check_day(self) -> None:
        """Roll over at midnight."""
        today = self._book.today()
        if today != self._known_today:
            self._known_today = today
            with contextlib.suppress(OSError, sqlite3.Error):
                self._book.back_up()
            self.refresh(animate=False)

    # ----- header actions -----

    def toggle_theme(self) -> None:
        """Switch between light and dark, rebuilding the window."""
        dark = self.colours is DARK
        self.call(self._book.set_setting, "theme", "light" if dark else "dark")
        self._build()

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
        """Open the records window (not ported yet)."""
        self.say(f"Records: {NOT_YET}")

    def open_mini(self) -> None:
        """Switch to the mini view (not ported yet)."""
        self.say(f"Mini view: {NOT_YET}")

    # ----- closing -----

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt's name
        """Remember the window size, then close the profile's database."""
        if not self.isMaximized():
            self.call(self._book.set_setting, "window", f"{self.width()}x{self.height()}")
        self._day_timer.stop()
        self.sounds.stop()
        self._book.close()
        super().closeEvent(event)
        self.closed.emit()
