"""The character sheet: level, name, streak, XP and the stats' levels (Qt)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QMouseEvent, QResizeEvent
from PySide6.QtWidgets import (
    QBoxLayout,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from numbergoup.design import SPACE_L, SPACE_S, SPACE_XL, SPACE_XS, TITLE_MEDIUM
from numbergoup.domain.progress import Progress, Records, character_title, next_title
from numbergoup.domain.settings import CHARACTER_NAME
from numbergoup.palette import tint
from numbergoup.ui_qt.stat_levels import StatLevels
from numbergoup.ui_qt.widgets.banner import with_banner
from numbergoup.ui_qt.widgets.count_up import CountUp
from numbergoup.ui_qt.widgets.glide_bar import GlideBar
from numbergoup.ui_qt.widgets.level_badge import LevelBadge
from numbergoup.ui_qt.widgets.pill import Pill
from numbergoup.ui_qt.widgets.sparks import BIG, burst
from numbergoup.ui_qt.widgets.tip import tip

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import CharacterHost

DEFAULT_NAME = "Adventurer"
BADGE = 64
"""The level badge's size with the stats under the character (a narrow panel)."""
BADGE_ROOMY = 80
"""The level badge's size with the stats beside it (a wide panel, with room to spare)."""
BAR_WIDTH = 240
"""The XP bar's smallest width; it widens with the panel, up to :data:`BAR_MOST`."""
BAR_MOST = 520
"""The XP bar's largest width, so a very wide panel doesn't stretch it thin."""


def named(widget: QLabel, name: str) -> QLabel:
    """Give ``widget`` an object name for the stylesheet."""
    widget.setObjectName(name)
    return widget


TITLE = "Your Character"


class CharacterStrip(QFrame):
    """Level badge, name, streak and XP, with the stats' levels beside them (or under them)."""

    def __init__(self, host: CharacterHost, parent: QWidget | None = None) -> None:
        """Build the strip; call :meth:`refresh` after XP changes."""
        super().__init__(parent)
        self._host = host
        self._book = host.book
        palette = host.colours
        self.setObjectName("card")

        # Two groups side by side (stacked when the panel is narrow) that share the width
        # (two parts to the character, three to the stats), their bars widening with it,
        # and sit centred in the panel's height rather than stretched up and down.
        body = self._body = QVBoxLayout()
        body.setContentsMargins(SPACE_XL, SPACE_L, SPACE_XL, SPACE_L)
        body.setSpacing(0)
        self._row = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self._row.setContentsMargins(0, 0, 0, 0)
        self._row.setSpacing(SPACE_XL)
        body.addStretch(1)
        body.addLayout(self._row)
        body.addStretch(1)
        with_banner(self, body).addWidget(named(QLabel(TITLE), "heading"))

        identity = QWidget()
        who = QHBoxLayout(identity)
        who.setContentsMargins(0, 0, 0, 0)
        who.setSpacing(SPACE_L)
        self._badge = LevelBadge(palette, size=BADGE_ROOMY)  # side by side to start
        who.addWidget(self._badge, 0, Qt.AlignmentFlag.AlignVCenter)
        info = QVBoxLayout()
        info.setContentsMargins(0, 0, 0, 0)
        info.setSpacing(SPACE_XS)
        name_row = QHBoxLayout()
        name_row.setSpacing(SPACE_S)
        self._name = named(QLabel(), "name")
        self._name.setStyleSheet(f"font-size: {TITLE_MEDIUM.size}px; font-weight: 600;")
        self._name.setCursor(Qt.CursorShape.PointingHandCursor)
        self._name.setToolTip("Click to rename your character")
        self._name.installEventFilter(self)
        name_row.addWidget(self._name)
        self._streak = Pill("", palette.amber, tint(palette.amber, palette))
        name_row.addWidget(self._streak, 0, Qt.AlignmentFlag.AlignVCenter)
        name_row.addStretch(1)
        info.addLayout(name_row)
        self._title = named(QLabel(), "small")
        info.addWidget(self._title)
        info.addSpacing(SPACE_XS)
        bar_row = QHBoxLayout()
        bar_row.setSpacing(SPACE_S)
        self._bar = GlideBar(palette.primary, palette.border, width=BAR_WIDTH, height=10)
        self._bar.setMinimumWidth(BAR_WIDTH)
        self._bar.setMaximumWidth(BAR_MOST)
        self._bar.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        bar_row.addWidget(self._bar, 1, Qt.AlignmentFlag.AlignVCenter)
        self._xp = named(QLabel(), "tiny")
        self._needed = 0
        self._xp_count = CountUp(self._xp, lambda into: f"{into} / {self._needed} XP")
        bar_row.addWidget(self._xp)
        info.addLayout(bar_row)
        who.addLayout(info, 1)
        self._identity = identity
        identity.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        self._row.addWidget(identity, 2)
        self.stats = StatLevels(palette)
        self.stats.set_roomy(True)
        self.stats.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        self._row.addWidget(self.stats, 3)

        self._character_level: int | None = None
        self.refresh(animate=False)

    def fit_to(self, *, short: bool, narrow: bool) -> None:
        """Fit any size: the strip chooses side by side or stacked by its own width."""
        del short, narrow

    def side_by_side(self, width: int) -> bool:
        """Return whether the character and the stats fit side by side in ``width``."""
        margins = self._body.contentsMargins()
        need = (
            self._identity.sizeHint().width()
            + self._row.spacing()
            + self.stats.sizeHint().width()
            + margins.left()
            + margins.right()
        )
        return width >= need

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt's name
        """Stack the stats under the character when there isn't room beside it."""
        super().resizeEvent(event)
        direction = (
            QBoxLayout.Direction.LeftToRight
            if self.side_by_side(event.size().width())
            else QBoxLayout.Direction.TopToBottom
        )
        if self._row.direction() != direction:
            self._row.setDirection(direction)
            roomy = direction == QBoxLayout.Direction.LeftToRight
            size = BADGE_ROOMY if roomy else BADGE
            self._badge.setFixedSize(size, size)
            self.stats.set_roomy(roomy)

    def refresh(self, *, animate: bool = True) -> None:
        """Show the latest levels and streak, gliding the bars if ``animate``."""
        palette = self._host.colours
        character = self._book.progress.character()
        records = self._book.progress.records()
        streak = records.current_streak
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
        self._needed = character.needed
        if animate:
            self._xp_count.show(character.into)
        else:
            self._xp_count.value = character.into
            self._xp.setText(f"{character.into} / {character.needed} XP")
        self.stats.show_levels(self._book.progress.stats())
        self._explain(character, records)
        previous_level = self._character_level or character.level
        if animate:
            levelled = character.level > previous_level
            self._bar.glide_to(character.fraction, wrapped=levelled)
            if levelled:
                self._badge.flourish()
                centre = self._badge.rect().center()
                burst(self, self._badge.mapTo(self, centre), palette.primary, BIG)
        else:
            self._bar.set(character.fraction)
        self._character_level = character.level

    def _explain(self, character: Progress, records: Records) -> None:
        """Say what each part of the sheet means, in its tooltip."""
        palette = self._host.colours
        left = character.needed - character.into
        up = character.level + 1
        rank = next_title(character.level)
        ranks = (
            f"Next rank: {rank[1]}, at level {rank[0]}." if rank else "The highest rank there is."
        )
        self._badge.setToolTip(
            tip(
                palette,
                f"Level {character.level} · {character_title(character.level)}",
                f"{left:,} XP to level {up}.",
                ranks,
                "Every task you finish adds XP; rarer tasks add more.",
            )
        )
        self._title.setToolTip(tip(palette, f"{character.total:,} XP earned in all", ranks))
        progress = tip(
            palette,
            f"{character.into:,} / {character.needed:,} XP",
            f"Through level {character.level}: {left:,} more to reach level {up}.",
        )
        self._bar.setToolTip(progress)
        self._xp.setToolTip(progress)
        best = f"Your longest: {records.longest_streak:,} days."
        self._streak.setToolTip(
            tip(
                palette,
                f"{records.current_streak}-day streak",
                "Days in a row with at least one task done.",
                best,
            )
            if records.current_streak
            else tip(palette, "No streak yet", "Finish a task today to start one.", best)
        )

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
