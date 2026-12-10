"""The small always-on-top window (Qt): today's remaining tasks, hold to complete, quick add."""

from __future__ import annotations

import contextlib
import re
from typing import TYPE_CHECKING, TypeVar

from PySide6.QtCore import QPoint, QSize, Qt, QTimer
from PySide6.QtGui import QCloseEvent, QEnterEvent, QGuiApplication, QMouseEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from numbergoup.design import CORNER_S, SPACE_M, SPACE_S, SPACE_XS
from numbergoup.domain.constants import APP_NAME
from numbergoup.domain.corner import Corner
from numbergoup.domain.progress import character_title
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import DEFAULT_SKILL, suggest_skills
from numbergoup.domain.tasks import TaskState
from numbergoup.games.coin import coin_for
from numbergoup.palette import rarity_colour
from numbergoup.ui_qt.style import set_kind, stylesheet
from numbergoup.ui_qt.widgets.glide_bar import GlideBar
from numbergoup.ui_qt.widgets.hold_orb import HoldOrb
from numbergoup.wording.coin import coin_text

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import MiniHost

DEFAULT_SIZE = QSize(330, 560)
MARGIN = 12
STATUS_MS = 6000
SIZE_SETTING = "mini.size"
ON_TOP_SETTING = "mini.on_top"
CORNER_SETTING = "mini.corner"
W = TypeVar("W", bound=QWidget)


def named(widget: W, name: str) -> W:
    """Give ``widget`` an object name for the stylesheet."""
    widget.setObjectName(name)
    return widget


class MiniRow(QFrame):
    """A compact task row; hold it to complete the task."""

    def __init__(self, host: MiniHost, state: TaskState) -> None:
        """Build the row for ``state``."""
        super().__init__()
        palette = host.colours
        self.host = host
        self.state = state
        self.task = state.task
        self.locked: str | None = None
        colour = rarity_colour(self.task.rarity, palette)
        self.setObjectName("miniRow")
        self.setStyleSheet(
            f"QFrame#miniRow {{ background: transparent; border-radius: {CORNER_S}px; }}"
            f" QFrame#miniRow:hover {{ background: {palette.hover}; }}"
        )
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        row = QHBoxLayout(self)
        row.setContentsMargins(SPACE_S, SPACE_XS, SPACE_S, SPACE_XS)
        row.setSpacing(SPACE_S)
        self.orb = HoldOrb(palette, colour, size=20)
        row.addWidget(self.orb, alignment=Qt.AlignmentFlag.AlignTop)
        column = QVBoxLayout()
        column.setSpacing(0)
        title = QLabel(self.task.title)
        title.setWordWrap(True)
        title.setStyleSheet(
            f"color: {palette.text if self.task.rarity is Rarity.COMMON else colour};"
        )
        column.addWidget(title)
        coin = coin_text(coin_for(self.task.rarity))
        extra = f"   ▲ {state.streak}" if state.streak >= 2 else ""
        column.addWidget(named(QLabel(f"+{state.reward} XP  {coin}{extra}"), "tiny"))
        row.addLayout(column, 1)

    @property
    def done(self) -> bool:
        """Return whether the task is done today."""
        return self.state.done_today or self.orb.done

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Start charging."""
        if event.button() == Qt.MouseButton.LeftButton:
            self.host.begin_hold(self)
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Let go."""
        if event.button() == Qt.MouseButton.LeftButton:
            self.host.end_hold(self)
        event.accept()

    def enterEvent(self, event: QEnterEvent) -> None:  # noqa: N802 - Qt's name
        """Hint that it can be held."""
        self.orb.set_hover(True)
        super().enterEvent(event)

    def leaveEvent(self, event: object) -> None:  # noqa: N802 - Qt's name
        """Stop hinting."""
        self.orb.set_hover(False)
        super().leaveEvent(event)  # type: ignore[arg-type]


class MiniWindow(QWidget):
    """A small window listing what's left today, with a quick-add box."""

    def __init__(self, host: MiniHost) -> None:
        """Create the window (the caller shows it) and place it in its corner."""
        super().__init__(None, Qt.WindowType.Window)
        self.host = host
        self._book = host.book
        self.setWindowTitle(f"{APP_NAME} mini")
        self.setMinimumSize(270, 300)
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
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(SPACE_M, SPACE_M, SPACE_M, SPACE_M)
        self._layout.setSpacing(8)
        self._content: QWidget | None = None
        self.rebuild()

    # ----- building -----

    def rebuild(self) -> None:
        """Redraw in the current palette (after a theme change, too)."""
        palette = self.host.colours
        self.setStyleSheet(stylesheet(palette))
        if self._content is not None:
            self._layout.removeWidget(self._content)
            self._content.deleteLater()
        content = QWidget()
        box = QVBoxLayout(content)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(8)

        top = QHBoxLayout()
        heading = QVBoxLayout()
        heading.setSpacing(SPACE_XS)
        heading.addWidget(named(QLabel("Today"), "heading"))
        self._level = named(QLabel(""), "small")
        heading.addWidget(self._level)
        self._bar = GlideBar(palette.primary, palette.border, width=150, height=5)
        self._bar.setFixedWidth(150)
        heading.addWidget(self._bar)
        top.addLayout(heading)
        top.addStretch(1)
        full = QPushButton("Full view")
        set_kind(full, kind="primary", size="small")
        full.clicked.connect(lambda _checked=False: self.host.close_mini())
        top.addWidget(full, alignment=Qt.AlignmentFlag.AlignTop)
        box.addLayout(top)

        controls = QHBoxLayout()
        controls.setSpacing(SPACE_S)
        self._top_button = QPushButton("")
        self._top_button.clicked.connect(lambda _checked=False: self.toggle_on_top())
        controls.addWidget(self._top_button)
        self._corner_button = QPushButton("")
        set_kind(self._corner_button, kind="ghost")
        self._corner_button.clicked.connect(lambda _checked=False: self.cycle_corner())
        controls.addWidget(self._corner_button)
        controls.addStretch(1)
        box.addLayout(controls)

        card = named(QFrame(), "card")
        inside = QVBoxLayout(card)
        inside.setContentsMargins(SPACE_S, SPACE_S, SPACE_S, SPACE_S)
        self._scroll = QScrollArea()
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.viewport().setAutoFillBackground(False)
        inside.addWidget(self._scroll)
        box.addWidget(card, 1)

        self._status = named(QLabel(""), "status")
        box.addWidget(self._status)
        self.quick_add = QLineEdit()
        self.quick_add.setPlaceholderText("Quick add a daily task")
        self.quick_add.returnPressed.connect(self.add)
        box.addWidget(self.quick_add)
        self._layout.addWidget(content)
        self._content = content
        self._paint_controls()
        self.refresh()

    def refresh(self) -> None:
        """Redraw from the current data."""
        book, palette = self._book, self.host.colours
        character = book.progress.character()
        streak = book.progress.records().current_streak
        self._level.setText(
            f"Level {character.level} {character_title(character.level)}"
            + (f"  ·  ▲ {streak}-day streak" if streak else "")
        )
        self._bar.set(character.fraction)
        holder = named(QWidget(), "galleryInner")
        column = QVBoxLayout(holder)
        column.setContentsMargins(0, 0, 4, 0)
        column.setSpacing(0)
        journal = book.journal.state()
        line = (
            f"Journal: {journal.bullets} bullets · {journal.tier.label}"
            if journal.tier
            else "Journal: nothing written yet today"
        )
        colour = rarity_colour(journal.tier, palette) if journal.tier else palette.faint
        journal_label = QLabel(line)
        journal_label.setStyleSheet(
            f"color: {colour}; font-weight: 600; font-size: 9pt; padding: 6px;"
        )
        column.addWidget(journal_label)
        today = book.today()
        duties = [d.state for d in book.tasks.weekly_duties() if d.day == today and not d.done]
        daily = [state for state in book.tasks.daily() if not state.done_today]
        for heading, states in (("DUTIES TODAY", duties), ("DAILY", daily)):
            if not states:
                continue
            title = named(QLabel(heading), "tiny")
            title.setContentsMargins(SPACE_S, SPACE_S, 0, SPACE_XS)
            column.addWidget(title)
            for state in states:
                column.addWidget(MiniRow(self.host, state))
        if not duties and not daily:
            done = named(QLabel("Everything's done for today."), "faint")
            done.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            column.addWidget(done)
        column.addStretch(1)
        old = self._scroll.takeWidget()
        self._scroll.setWidget(holder)
        if old is not None:
            old.deleteLater()

    def rows(self) -> list[MiniRow]:
        """Return the task rows showing now."""
        holder = self._scroll.widget()
        return [] if holder is None else holder.findChildren(MiniRow)

    # ----- actions -----

    def _clear_status(self) -> None:
        self._status.setText("")

    def say(self, message: str, *, error: bool = False) -> None:
        """Show a short message under the list."""
        self._status.setText(message)
        set_kind(self._status, error=error)
        self._status_timer.start(STATUS_MS)

    def add(self) -> None:
        """Add the quick-add text as a common daily task."""
        text = self.quick_add.text()
        skills = suggest_skills(text) or (DEFAULT_SKILL,)
        if self.host.call(self._book.tasks.add, text, Rarity.COMMON, skills) is not None:
            self.quick_add.clear()
            self.say("Added.")

    def toggle_on_top(self) -> None:
        """Pin the window above others, or not."""
        self.on_top = not self.on_top
        self.host.call(self._book.set_setting, ON_TOP_SETTING, self.on_top)
        self._apply_on_top()
        self.show()
        self._paint_controls()

    def _apply_on_top(self) -> None:
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, self.on_top)

    def cycle_corner(self) -> None:
        """Move to the next corner of the screen (or leave it where it is)."""
        self.corner = self.corner.next()
        self.host.call(self._book.set_setting, CORNER_SETTING, self.corner.value)
        self._paint_controls()
        self.place_in_corner()

    def _paint_controls(self) -> None:
        if self.on_top:
            self._top_button.setText("✓  Pinned on top")
            set_kind(self._top_button, kind="secondary", size="small")
        else:
            self._top_button.setText("Pin on top")
            set_kind(self._top_button, kind="ghost", size="")
        self._corner_button.setText(f"Position: {self.corner.label}")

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
        """Closing the mini window brings back the full one."""
        super().closeEvent(event)
        self.host.close_mini()
