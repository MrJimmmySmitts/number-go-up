"""One task tile (Qt): press and hold to complete it, drag to scroll its gallery."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QContextMenuEvent, QEnterEvent, QMouseEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from numbergoup.domain.rarity import Rarity
from numbergoup.domain.schedule import describe_schedule
from numbergoup.domain.tasks import TaskState
from numbergoup.palette import mix, rarity_colour, skill_colour, tint
from numbergoup.ui_qt.gallery.scroller import Gallery
from numbergoup.ui_qt.widgets.hold_orb import HoldOrb
from numbergoup.ui_qt.widgets.pill import Pill

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import CardHost


class TaskCard(QFrame):
    """One task tile. Press and hold it to complete the task; drag to scroll its gallery."""

    def __init__(
        self,
        host: CardHost,
        state: TaskState,
        *,
        gallery: Gallery | None = None,
        badge: tuple[str, str] | None = None,
        locked: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        """Build the tile (the caller places it).

        Args:
            host: What the card may use from the window.
            state: The task and how it stands today.
            gallery: The gallery the card scrolls with, if any.
            badge: Text and colour for a small tag, such as ``("TODAY", blue)``.
            locked: If set, holding the card shows this message instead of completing it.
            parent: The widget the card belongs to.
        """
        super().__init__(parent)
        palette = host.colours
        self.host = host
        self.state = state
        self.task = state.task
        self.locked = locked
        self._gallery = gallery
        finished = state.done_today
        colour = rarity_colour(self.task.rarity, palette)
        rest = palette.raised if finished or locked else palette.surface
        outline = mix(palette.border, colour, 0.25 if locked else 0.5)
        self.setObjectName("taskcard")
        self.setStyleSheet(
            f"QFrame#taskcard {{ background: {rest}; border: 1px solid {outline};"
            f" border-radius: 14px; }}"
            f" QFrame#taskcard:hover {{ background: {palette.hover}; }}"
        )
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(118)

        box = QVBoxLayout(self)
        box.setContentsMargins(10, 8, 10, 8)
        box.setSpacing(3)
        top = QHBoxLayout()
        top.setSpacing(5)
        if badge is not None:
            text, tone = badge
            top.addWidget(Pill(text, tone, tint(tone, palette)))
        tag = self.task.rarity.label.upper()
        if self.task.starred and badge is None:
            tag = "★ " + tag
        rarity = QLabel(tag)
        rarity.setStyleSheet(f"color: {colour}; font-size: 8pt; font-weight: 700;")
        # Give way (clip) when a badge needs the room: the outline and title show rarity too.
        rarity.setMinimumWidth(1)
        rarity.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        top.addWidget(rarity, 1)
        if state.streak >= 2:
            streak = QLabel(f"▲{state.streak}")
            streak.setStyleSheet(f"color: {palette.amber}; font-size: 8pt; font-weight: 700;")
            top.addWidget(streak)
        self.orb = HoldOrb(palette, colour, done=finished)
        top.addWidget(self.orb)
        box.addLayout(top)

        title_colour = palette.text if self.task.rarity is Rarity.COMMON else colour
        title = QLabel(self.task.title)
        title.setWordWrap(True)
        title.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        strike = " text-decoration: line-through;" if finished else ""
        title.setStyleSheet(
            f"color: {palette.faint if finished or locked else title_colour};"
            f" font-weight: 600;{strike}"
        )
        box.addWidget(title, 1)

        bottom = QHBoxLayout()
        bottom.setSpacing(3)
        for skill in self.task.skills:
            tone = skill_colour(skill, palette)
            bottom.addWidget(
                Pill(
                    f"{skill.short} +{state.reward}",
                    palette.faint if finished else tone,
                    palette.track if finished else tint(tone, palette),
                )
            )
        bottom.addStretch(1)
        box.addLayout(bottom)

    @property
    def done(self) -> bool:
        """Return whether this card shows as done."""
        return self.state.done_today or self.orb.done

    # ----- mouse: hold to complete, drag to scroll, right-click for the menu -----

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Start a possible hold (and a possible drag)."""
        if event.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(event)
            return
        if self._gallery is not None:
            self._gallery.press(event.globalPosition().x())
        self.host.begin_hold(self)
        event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Turn the press into a drag once the pointer moves far enough."""
        if self._gallery is not None and self._gallery.drag(event.globalPosition().x()):
            self.host.cancel_hold(self)
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Let go: a hold ends (completing only if the ring was full)."""
        if event.button() != Qt.MouseButton.LeftButton:
            super().mouseReleaseEvent(event)
            return
        dragged = self._gallery.release() if self._gallery is not None else False
        self.host.end_hold(self, quiet=dragged)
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
        self.host.say(
            f"{self.task.title}  ·  {self.task.category.label}{schedule}  ·  {hint}", seconds=4
        )
        super().enterEvent(event)

    def leaveEvent(self, event: object) -> None:  # noqa: N802 - Qt's name
        """Stop hinting."""
        self.orb.set_hover(False)
        super().leaveEvent(event)  # type: ignore[arg-type]
