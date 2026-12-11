"""One task tile (Qt): press and hold to complete it.

A card in Material 3's list style: a tile on the left with the stats' emblems on the
first stat's tint (what it trains, at a glance), and beside it the rarity, the title,
the rewards and the category's picture. Every card in a grid is the same size
(:data:`CARD_HEIGHT`, between :data:`LEAST_WIDTH` and :data:`MOST_WIDTH` wide).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QContextMenuEvent, QEnterEvent, QMouseEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget
from sketchkit.palette import Palette, mix

from numbergoup.design import (
    BODY_MEDIUM,
    CORNER_M,
    LABEL_SMALL,
    SPACE_M,
    SPACE_S,
    SPACE_XS,
    TITLE_SMALL,
    roles,
)
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.schedule import describe_schedule
from numbergoup.domain.tasks import TaskState
from numbergoup.games.coin import coin_for
from numbergoup.palette import rarity_colour, stat_colour, tint
from numbergoup.ui_qt.widgets.emblem_view import EmblemView
from numbergoup.ui_qt.widgets.glow import Glow
from numbergoup.ui_qt.widgets.hold_orb import HoldOrb
from numbergoup.ui_qt.widgets.pill import Pill
from numbergoup.ui_qt.widgets.tip import tip
from numbergoup.wording.coin import coin_text

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import CardHost

LEAST_WIDTH = 248
"""The narrowest a card gets before its row takes one card fewer."""
MOST_WIDTH = 400
"""The widest a card gets, however wide its row."""
CARD_HEIGHT = 112
"""Every card's height: the tile, and room for a two-line title."""
TILE = 64
"""The emblems' tile, square."""
RESTING_GLOW = {Rarity.EPIC: 0.45, Rarity.LEGENDARY: 0.65}
"""How brightly the rarest cards glow untouched, in their rarity's colour."""


class TaskCard(QFrame):
    """One task tile. Press and hold it to complete the task."""

    def __init__(
        self,
        host: CardHost,
        state: TaskState,
        *,
        badge: tuple[str, str] | None = None,
        locked: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        """Build the tile (the caller places it).

        Args:
            host: What the card may use from the window.
            state: The task and how it stands today.
            badge: Text and colour for a small tag, such as ``("TODAY", blue)``.
            locked: If set, what holding the card says instead of completing it, after the
                title ("is due Friday", "was due Monday").
            parent: The widget the card belongs to.
        """
        super().__init__(parent)
        palette = host.colours
        self.host = host
        self.state = state
        self.task = state.task
        self.locked = locked
        finished = state.done_today
        colour = rarity_colour(self.task.rarity, palette)
        rest = palette.raised if finished or locked else palette.surface
        outline = mix(palette.border, colour, 0.25 if locked else 0.5)
        self.setObjectName("taskcard")
        self.setStyleSheet(
            f"QFrame#taskcard {{ background: {rest}; border: 1px solid {outline};"
            f" border-radius: {CORNER_M}px; }}"
            f" QFrame#taskcard:hover {{ background: {palette.hover}; }}"
        )
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        row = QHBoxLayout(self)
        row.setContentsMargins(SPACE_M, SPACE_S, SPACE_M, SPACE_S)
        row.setSpacing(SPACE_M)
        faded = bool(finished or locked)
        row.addWidget(self._tile(palette, colour, faded=faded), 0, Qt.AlignmentFlag.AlignVCenter)
        text = QVBoxLayout()
        text.setContentsMargins(0, 0, 0, 0)
        text.setSpacing(SPACE_XS)
        text.addLayout(self._top(palette, colour, badge, finished=finished))
        text.addWidget(self._title(palette, colour, finished=finished, faded=faded), 1)
        text.addLayout(self._bottom(palette, finished=finished))
        row.addLayout(text, 1)
        resting = 0.0 if finished or locked else RESTING_GLOW.get(self.task.rarity, 0.0)
        light = colour if resting else palette.primary
        self.glow = Glow(self, light, corner=CORNER_M, rest=resting)

    # ----- the card's parts -----

    def _tile(self, palette: Palette, colour: str, *, faded: bool) -> QFrame:
        """Return the leading tile: what the task trains, on its first stat's tint."""
        lead = stat_colour(self.task.skills[0], palette) if self.task.skills else colour
        tile = QFrame()
        tile.setObjectName("emblemTile")
        tile.setFixedSize(TILE, TILE)
        ground = palette.track if faded else tint(lead, palette)
        tile.setStyleSheet(
            f"QFrame#emblemTile {{ background: {ground}; border-radius: {CORNER_M}px; }}"
        )
        inside = QVBoxLayout(tile)
        inside.setContentsMargins(SPACE_S, SPACE_S, SPACE_S, SPACE_S)
        self.emblems = EmblemView(palette, self.task.skills, faded=faded)
        inside.addWidget(self.emblems)
        return tile

    def _top(
        self, palette: Palette, colour: str, badge: tuple[str, str] | None, *, finished: bool
    ) -> QHBoxLayout:
        """Return the top line: a badge, the rarity, a streak and the hold orb."""
        top = QHBoxLayout()
        top.setSpacing(SPACE_S)
        if badge is not None:
            label, tone = badge
            top.addWidget(Pill(label, tone, tint(tone, palette)))
        tag = self.task.rarity.label.upper()
        if self.task.starred and badge is None:
            tag = "★ " + tag
        rarity = QLabel(tag)
        rarity.setStyleSheet(
            f"color: {colour}; font-size: {LABEL_SMALL.size}px; font-weight: 700;"
        )
        rarity.setToolTip(
            tip(
                palette,
                f"{self.task.rarity.label} task",
                f"Worth {self.task.rarity.xp} XP; rarer tasks are worth more"
                " and take longer to hold.",
            )
            + ("<br>★ Starred: shown first." if self.task.starred else "")
        )
        # Give way (clip) when a badge needs the room: the outline and title show rarity too.
        rarity.setMinimumWidth(1)
        rarity.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        top.addWidget(rarity, 1)
        if self.state.streak >= 2:
            streak = QLabel(f"▲{self.state.streak}")
            streak.setStyleSheet(
                f"color: {palette.amber}; font-size: {LABEL_SMALL.size}px; font-weight: 700;"
            )
            streak.setToolTip(
                tip(
                    palette,
                    f"{self.state.streak}-day streak",
                    "Done this many days in a row.",
                    f"Its best: {self.state.best_streak} days.",
                )
            )
            top.addWidget(streak)
        self.orb = HoldOrb(palette, colour, done=finished)
        self.orb.setToolTip(
            tip(palette, "Done today", "Right-click to undo it.")
            if finished
            else tip(palette, "Press and hold to finish", "The ring fills as you hold.")
        )
        top.addWidget(self.orb)
        return top

    def _title(self, palette: Palette, colour: str, *, finished: bool, faded: bool) -> QLabel:
        """Return the task's title, in its rarity's colour unless Common, struck when done."""
        title_colour = palette.text if self.task.rarity is Rarity.COMMON else colour
        title = QLabel(self.task.title)
        title.setWordWrap(True)
        title.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        title.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Ignored)
        strike = " text-decoration: line-through;" if finished else ""
        title.setStyleSheet(
            f"color: {palette.muted if faded else title_colour};"
            f" font-size: {TITLE_SMALL.size}px; font-weight: {TITLE_SMALL.weight};{strike}"
        )
        return title

    def _bottom(self, palette: Palette, *, finished: bool) -> QHBoxLayout:
        """Return the bottom line: the XP and coin it earns, and its category's glyph."""
        bottom = QHBoxLayout()
        bottom.setSpacing(SPACE_XS)
        bonus = self.state.bonus_percent
        xp_tip = tip(
            palette,
            f"{self.state.reward} XP" + (" earned" if finished else " for finishing it"),
            *([f"Includes a {bonus}% streak bonus."] if bonus else []),
            "It goes to your level and to the stats it trains.",
        )
        coin = coin_for(self.task.rarity)
        coin_tip = tip(
            palette,
            coin_text(coin) + (" earned" if finished else " for finishing it"),
            "Your coin adds up in the title bar.",
        )
        for words, tone, explained in (
            (f"+{self.state.reward} XP", roles(palette).accent_text, xp_tip),
            (coin_text(coin), palette.amber, coin_tip),
        ):
            pill = Pill(
                words,
                palette.muted if finished else tone,
                palette.track if finished else tint(tone, palette),
            )
            pill.setToolTip(explained)
            bottom.addWidget(pill)
        bottom.addStretch(1)
        glyph = QLabel(self.task.category.glyph)
        glyph.setToolTip(tip(palette, self.task.category.label, "The task's category."))
        glyph.setStyleSheet(
            f"font-size: {BODY_MEDIUM.size}px;" + (" color: gray;" if finished else "")
        )
        bottom.addWidget(glyph)
        return bottom

    @property
    def done(self) -> bool:
        """Return whether this card shows as done."""
        return self.state.done_today or self.orb.done

    # ----- mouse: hold to complete, right-click for the menu -----

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Start a hold."""
        if event.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(event)
            return
        self.host.begin_hold(self)
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Let go: a hold ends (completing only if the ring was full)."""
        if event.button() != Qt.MouseButton.LeftButton:
            super().mouseReleaseEvent(event)
            return
        self.host.end_hold(self)
        event.accept()

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:  # noqa: N802 - Qt's name
        """Show the task's menu."""
        self.host.task_menu(event.globalPos(), self.state)

    def enterEvent(self, event: QEnterEvent) -> None:  # noqa: N802 - Qt's name
        """Hint what holding will do."""
        if not self.locked:
            self.orb.set_hover(True)
        if self.locked:
            hint = self.locked
        elif self.done:
            hint = "done today (Records lists it, with undo)"
        else:
            hint = "press and hold to complete"
        schedule = f"  ·  {describe_schedule(self.task.weekdays)}" if self.task.weekdays else ""
        stats = ", ".join(skill.label for skill in self.task.skills)
        self.host.say(
            f"{self.task.title}  ·  {self.task.category.label}  ·  {stats}{schedule}  ·  {hint}",
            seconds=4,
        )
        super().enterEvent(event)

    def leaveEvent(self, event: object) -> None:  # noqa: N802 - Qt's name
        """Stop hinting."""
        self.orb.set_hover(False)
        super().leaveEvent(event)  # type: ignore[arg-type]
