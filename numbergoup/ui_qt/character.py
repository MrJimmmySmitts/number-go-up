"""The character sheet: level, name, streak, XP and the stats' levels (Qt)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from numbergoup.domain.progress import character_title
from numbergoup.domain.settings import CHARACTER_NAME
from numbergoup.palette import tint
from numbergoup.ui_qt.stat_levels import StatLevels
from numbergoup.ui_qt.widgets.glide_bar import GlideBar
from numbergoup.ui_qt.widgets.level_badge import LevelBadge
from numbergoup.ui_qt.widgets.pill import Pill

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import CharacterHost

DEFAULT_NAME = "Adventurer"


def named(widget: QLabel, name: str) -> QLabel:
    """Give ``widget`` an object name for the stylesheet."""
    widget.setObjectName(name)
    return widget


class CharacterStrip(QFrame):
    """Level badge, name, streak and XP, with the stats' levels beside them."""

    def __init__(self, host: CharacterHost, parent: QWidget | None = None) -> None:
        """Build the strip; call :meth:`refresh` after XP changes."""
        super().__init__(parent)
        self._host = host
        self._book = host.book
        palette = host.colours
        self.setObjectName("card")

        row = QHBoxLayout(self)
        row.setAlignment(Qt.AlignmentFlag.AlignVCenter)  # centred when its panel is tall
        row.setContentsMargins(18, 12, 18, 12)
        row.setSpacing(12)
        self._badge = LevelBadge(palette)
        row.addWidget(self._badge)

        info = QVBoxLayout()
        info.setSpacing(2)
        name_row = QHBoxLayout()
        name_row.setSpacing(8)
        self._name = named(QLabel(), "name")
        self._name.setStyleSheet("font-size: 13pt; font-weight: 600;")
        self._name.setCursor(Qt.CursorShape.PointingHandCursor)
        self._name.setToolTip("Click to rename your character")
        self._name.installEventFilter(self)
        name_row.addWidget(self._name)
        self._streak = Pill("", palette.amber, tint(palette.amber, palette))
        name_row.addWidget(self._streak)
        name_row.addStretch(1)
        info.addLayout(name_row)
        self._title = named(QLabel(), "small")
        info.addWidget(self._title)
        bar_row = QHBoxLayout()
        bar_row.setSpacing(8)
        self._bar = GlideBar(palette.primary, palette.border, width=160, height=7)
        self._bar.setFixedWidth(160)
        bar_row.addWidget(self._bar, alignment=Qt.AlignmentFlag.AlignVCenter)
        self._xp = named(QLabel(), "tiny")
        bar_row.addWidget(self._xp)
        bar_row.addStretch(1)
        info.addLayout(bar_row)
        row.addLayout(info)
        row.addStretch(1)
        self.stats = StatLevels(palette)
        row.addWidget(self.stats)

        self._character_level: int | None = None
        self.refresh(animate=False)

    def fit_to(self, *, short: bool, narrow: bool) -> None:
        """Fit any size: it's one row tall and narrow already."""
        del short, narrow

    def refresh(self, *, animate: bool = True) -> None:
        """Show the latest levels and streak, gliding the bars if ``animate``."""
        palette = self._host.colours
        character = self._book.progress.character()
        streak = self._book.progress.records().current_streak
        self._badge.set(character.level)
        self._name.setText(self._book.setting(CHARACTER_NAME, DEFAULT_NAME))
        if streak:
            self._streak.recolour(
                palette.amber, tint(palette.amber, palette), f"▲ {streak}-day streak"
            )
        else:
            self._streak.recolour(palette.faint, palette.track, "No streak yet")
        self._title.setText(
            f"Level {character.level} {character_title(character.level)}"
            f"  ·  {character.total:,} XP earned"
        )
        self._xp.setText(f"{character.into} / {character.needed} XP")
        self.stats.show_levels(self._book.progress.stats())
        previous_level = self._character_level or character.level
        if animate:
            self._bar.glide_to(character.fraction, wrapped=character.level > previous_level)
        else:
            self._bar.set(character.fraction)
        self._character_level = character.level

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802 - Qt's name
        """Rename on a click of the name."""
        if (
            watched is self._name
            and isinstance(event, QMouseEvent)
            and event.type() == QEvent.Type.MouseButtonRelease
            and event.button() == Qt.MouseButton.LeftButton
        ):
            self.rename()
            return True
        return super().eventFilter(watched, event)

    def rename(self) -> None:
        """Ask for a new character name."""
        name, ok = QInputDialog.getText(
            self._host.dialog_parent(),
            "Character name",
            "What should your character be called?",
            text=self._book.setting(CHARACTER_NAME, DEFAULT_NAME),
        )
        if ok and name.strip():
            self._host.call(self._book.set_setting, CHARACTER_NAME, " ".join(name.split()))
            self.refresh(animate=False)
