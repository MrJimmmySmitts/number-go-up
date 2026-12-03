"""A room in the Taproom: its icon, stat and purpose, and the way into its game."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from numbergoup.games.taproom import Room
from numbergoup.palette import skill_colour
from numbergoup.ui_qt.games.taproom.look import ROOM_ICONS
from numbergoup.ui_qt.style import rgba, set_kind

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import TaproomHost

ICON_SIZE = 56
PLAYABLE = {
    Room.GARDEN: "Plant seeds; harvests stock the kitchen.",
    Room.FORGE: "Strike while the band glows; pieces make fittings for upgrades.",
    Room.LIBRARY: "Slide the blocks into order; solves make blueprints for upgrades.",
    Room.OBSERVATORY: "Join the stars to match a sketch; charted ones bless the takings.",
    Room.HEARTH: "Keep the fire stoked; its warmth buys cosy upgrades.",
    Room.BOARD: "Choose the way on short trips; trophies buy upgrades.",
}


def opener(host: TaproomHost, room: Room) -> Callable[[], None]:
    """Return what opens ``room``'s game."""
    openers = {
        Room.GARDEN: host.open_garden,
        Room.FORGE: host.open_forge,
        Room.LIBRARY: host.open_library,
        Room.OBSERVATORY: host.open_observatory,
        Room.HEARTH: host.open_hearth,
        Room.BOARD: host.open_adventurers,
    }
    return openers[room]


class RoomCard(QFrame):
    """One room: what it's for, and Enter for its game."""

    def __init__(self, host: TaproomHost, room: Room, parent: QWidget | None = None) -> None:
        """Show ``room``."""
        super().__init__(parent)
        self.host = host
        self.room = room
        self.setObjectName("roomCard")
        set_kind(self, built=True)
        colour = skill_colour(room.stat, host.colours)
        box = QVBoxLayout(self)
        box.setContentsMargins(16, 14, 16, 14)
        box.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(12)
        icon = QLabel(ROOM_ICONS[room])
        icon.setObjectName("roomIcon")
        icon.setFixedSize(ICON_SIZE, ICON_SIZE)
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setStyleSheet(f"background: {rgba(colour, 0.16)};")
        top.addWidget(icon)
        names = QVBoxLayout()
        names.setSpacing(2)
        name = QLabel(room.label)
        name.setObjectName("heading")
        names.addWidget(name)
        stat = QLabel(f"{room.stat.label} game")
        stat.setStyleSheet(f"color: {colour}; font-weight: 600;")
        names.addWidget(stat)
        top.addLayout(names, 1)
        box.addLayout(top)

        blurb = QLabel(room.blurb)
        blurb.setObjectName("small")
        blurb.setWordWrap(True)
        box.addWidget(blurb)
        box.addStretch(1)

        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        self.note = QLabel(PLAYABLE[room])
        self.note.setObjectName("faint")
        self.note.setWordWrap(True)
        bottom.addWidget(self.note, 1)
        self.enter = QPushButton("Enter ›")
        set_kind(self.enter, kind="primary", size="small")
        enter = opener(host, room)
        self.enter.clicked.connect(lambda _checked=False: enter())
        bottom.addWidget(self.enter, 0, Qt.AlignmentFlag.AlignBottom)
        box.addLayout(bottom)
