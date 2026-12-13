"""The mini window's rows (Qt), as the phone draws them: hold rows, waiting duties, done today.

The mini window is the phone's Town Square on the desktop, so its rows match the
phone's (:mod:`~numbergoup.ui_mobile.views.hold`): a ring to hold, the title in its
rarity's colour, and the same second line (:func:`~numbergoup.pocket.words.subtitle`).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QEnterEvent, QMouseEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from numbergoup.design import CORNER_M, LABEL_SMALL, SPACE_M, SPACE_S, SPACE_XS, roles
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.tasks import TaskState
from numbergoup.palette import rarity_colour
from numbergoup.pocket.board import WeekDuty
from numbergoup.pocket.today import TodayTask
from numbergoup.pocket.words import subtitle
from numbergoup.ui_qt.pictures import show_coins
from numbergoup.ui_qt.widgets.hold_orb import HoldOrb
from numbergoup.ui_qt.widgets.pill import Pill
from numbergoup.ui_qt.widgets.tip import card
from numbergoup.ui_qt.widgets.tip import item as tip_item
from numbergoup.wording.item_cards import task_card

if TYPE_CHECKING:
    from sketchkit.palette import Palette

    from numbergoup.ui_qt.host import MiniHost

RING = 30
"""The hold ring's size, as the phone's (``RING_SIZE``, a little under it)."""


def _framed(name: str, palette: Palette, *, edge: str | None = None) -> QFrame:
    """Return a row's frame: the card surface, the border (or ``edge``), the phone's corners."""
    frame = QFrame()
    frame.setObjectName(name)
    frame.setStyleSheet(
        f"QFrame#{name} {{ background: {palette.surface}; border-radius: {CORNER_M}px;"
        f" border: 1px solid {edge or palette.border}; }}"
        f" QFrame#{name}:hover {{ background: {palette.hover}; }}"
    )
    return frame


class MiniRow(QFrame):
    """A task to do now; hold it until its ring fills to complete it."""

    def __init__(
        self, host: MiniHost, item: TodayTask, state: TaskState, late: str | None = None
    ) -> None:
        """Build the row for ``item`` (``state`` is the same task, for the hold).

        A ``late`` one was missed (``was due Monday``): holding it asks before it's done.
        """
        super().__init__()
        palette = host.colours
        self.host = host
        self.item = item
        self.state = state
        self.task = state.task
        self.locked: str | None = None
        self.late = late or None
        colour = rarity_colour(item.rarity, palette)
        self.setObjectName("miniRow")
        self.setStyleSheet(
            f"QFrame#miniRow {{ background: {palette.surface}; border-radius: {CORNER_M}px;"
            f" border: 1px solid {palette.border}; }}"
            f" QFrame#miniRow:hover {{ background: {palette.hover}; border-color: {colour}; }}"
        )
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(tip_item(palette, task_card(state)))
        row = QHBoxLayout(self)
        row.setContentsMargins(SPACE_M, SPACE_S, SPACE_M, SPACE_S)
        row.setSpacing(SPACE_M)
        self.orb = HoldOrb(palette, colour, size=RING)
        row.addWidget(self.orb)
        words = QVBoxLayout()
        words.setSpacing(SPACE_XS)
        title = QLabel(item.title)
        title.setWordWrap(True)
        title.setStyleSheet(
            "background: transparent; border: none;"
            f" color: {palette.text if item.rarity is Rarity.COMMON else colour};"
        )
        words.addWidget(title)
        second = QLabel()
        second.setStyleSheet(
            f"background: transparent; border: none; color: {colour};"
            f" font-size: {LABEL_SMALL.size}px;"
        )
        show_coins(second, subtitle(item))
        words.addWidget(second)
        row.addLayout(words, 1)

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


def badge(text: str, colour: str, palette: Palette) -> Pill:
    """Return a weekly duty's badge (``TODAY``, ``THU``, ``MISSED MON``), as on the phone."""
    return Pill(text, colour, roles(palette).accent_soft)


def waiting_row(duty: WeekDuty, palette: Palette, not_yet: Callable[[WeekDuty], None]) -> QFrame:
    """Return a duty that can't be done today: its badge, title and why, faint; a click says."""
    frame = _framed("miniWaiting", palette)
    frame.setCursor(Qt.CursorShape.PointingHandCursor)
    frame.setToolTip(card(palette, duty.task.title, kind="Weekly duty", hint=f"It {duty.due}."))
    frame.mousePressEvent = lambda _event: not_yet(duty)  # type: ignore[method-assign,assignment]
    box = QVBoxLayout(frame)
    box.setContentsMargins(SPACE_M, SPACE_S, SPACE_M, SPACE_S)
    box.setSpacing(SPACE_XS)
    top = QHBoxLayout()
    top.addWidget(badge(duty.badge, palette.muted, palette))
    top.addStretch(1)
    box.addLayout(top)
    for text, size in ((duty.task.title, None), (subtitle(duty.task), LABEL_SMALL.size)):
        label = QLabel()
        label.setWordWrap(True)
        label.setStyleSheet(
            f"background: transparent; border: none; color: {palette.muted};"
            + (f" font-size: {size}px;" if size else "")
        )
        show_coins(label, text)
        box.addWidget(label)
    return frame


def done_row(item: TodayTask, palette: Palette, undo: Callable[[TodayTask], None]) -> QWidget:
    """Return a task done today: a tick, its title, and **Undo**, as on the phone."""
    holder = QWidget()
    row = QHBoxLayout(holder)
    row.setContentsMargins(SPACE_S, 0, 0, 0)
    row.setSpacing(SPACE_S)
    tick = QLabel("✓")
    tick.setStyleSheet(f"color: {palette.green}; font-weight: 700;")
    row.addWidget(tick)
    title = QLabel(item.title)
    title.setWordWrap(True)
    title.setStyleSheet(f"color: {palette.muted};")
    row.addWidget(title, 1)
    button = QPushButton("Undo")
    button.setProperty("kind", "link")
    button.clicked.connect(lambda _checked=False: undo(item))
    row.addWidget(button)
    return holder
