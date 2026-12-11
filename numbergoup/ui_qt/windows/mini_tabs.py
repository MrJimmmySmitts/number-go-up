"""The mini window's icon bar: one icon for each page, along the foot, like the phone's tabs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QSizePolicy,
    QToolButton,
    QWidget,
)

from numbergoup.design import CORNER_M, LABEL_SMALL, SPACE_XS, roles
from numbergoup.licensing import Feature

if TYPE_CHECKING:
    from sketchkit.palette import Palette


@dataclass(frozen=True)
class MiniPage:
    """One page of the mini window: its key, its icon and name, and what unlocks it."""

    key: str
    icon: str
    label: str
    feature: Feature | None = None


TASKS = "tasks"
NOTES = "notes"
JOURNAL = "journal"
CALENDAR = "calendar"
QUEST_BOARD = "quest-board"
COFFERS = "coffers"

PAGES = (
    MiniPage(TASKS, "✅", "Tasks"),
    MiniPage(NOTES, "🗒", "Notes"),
    MiniPage(JOURNAL, "📖", "Journal"),
    MiniPage(CALENDAR, "📅", "Calendar", Feature.CALENDAR),
    MiniPage(QUEST_BOARD, "🗺", "Quests", Feature.QUEST_BOARD),
    MiniPage(COFFERS, "💰", "Coffers", Feature.COFFERS),
)
"""The pages, in the bar's order: the two used most first."""
KEYS = tuple(page.key for page in PAGES)


def page_or_tasks(key: object) -> str:
    """Return ``key`` if it names a page (a saved setting), else Tasks."""
    return key if isinstance(key, str) and key in KEYS else TASKS


ICON_SIZE = 20
"""How big an icon is drawn over its name."""


def glyph_icon(glyph: str, size: int = ICON_SIZE) -> QIcon:
    """Draw ``glyph`` (an emoji or symbol) as an icon, sharp on high-density screens."""
    scale = 2
    pixmap = QPixmap(size * scale, size * scale)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    font = QFont()
    font.setPixelSize(round(size * scale * 0.8))
    painter.setFont(font)
    painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, glyph)
    painter.end()
    pixmap.setDevicePixelRatio(scale)
    return QIcon(pixmap)


class MiniTabs(QFrame):
    """A row of icons with their names under them; one is chosen at a time."""

    chosen = Signal(str)

    def __init__(self, palette: Palette, current: str, parent: QWidget | None = None) -> None:
        """Show every page's icon, with ``current`` chosen."""
        super().__init__(parent)
        self.setObjectName("miniTabs")
        accent = roles(palette)
        self.setStyleSheet(
            f"QFrame#miniTabs {{ background: {palette.surface};"
            f" border-top: 1px solid {palette.border}; }}"
            f" QToolButton {{ background: transparent; border: none; color: {palette.muted};"
            f" border-radius: {CORNER_M}px; padding: {SPACE_XS}px 0;"
            f" font-size: {LABEL_SMALL.size}px; }}"
            f" QToolButton:hover {{ background: {palette.hover}; color: {palette.text}; }}"
            f" QToolButton:checked {{ background: {accent.accent_soft};"
            f" color: {accent.accent_text}; font-weight: 600; }}"
        )
        row = QHBoxLayout(self)
        row.setContentsMargins(SPACE_XS, SPACE_XS, SPACE_XS, SPACE_XS)
        row.setSpacing(SPACE_XS)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self.buttons: dict[str, QToolButton] = {}
        for page in PAGES:
            button = QToolButton()
            button.setText(page.label)
            button.setIcon(glyph_icon(page.icon))
            button.setIconSize(QSize(ICON_SIZE, ICON_SIZE))
            button.setCheckable(True)
            button.setChecked(page.key == current)
            button.setAccessibleName(page.label)
            button.setToolTip(page.label)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            button.setMinimumWidth(0)
            button.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            font = button.font()
            font.setPixelSize(LABEL_SMALL.size)
            button.setFont(font)
            button.clicked.connect(lambda _checked=False, key=page.key: self.chosen.emit(key))
            self._group.addButton(button)
            row.addWidget(button, 1)
            self.buttons[page.key] = button

    def choose(self, key: str) -> None:
        """Show ``key``'s icon as chosen (without saying so)."""
        self.buttons[key].setChecked(True)
