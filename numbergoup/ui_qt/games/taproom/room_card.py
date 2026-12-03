"""A room in the Taproom: its icon, stat and purpose, and building it."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from numbergoup.games.taproom import Room
from numbergoup.palette import skill_colour
from numbergoup.service.taproom import RoomState
from numbergoup.ui_qt.games.taproom.look import ROOM_ICONS, coin_text
from numbergoup.ui_qt.style import rgba, set_kind

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import TaproomHost

ICON_SIZE = 56
BUILT = "Built ✓"
GAME_COMING = "Its game opens in a later update; until then it adds to the takings."
PLAYABLE = {
    Room.GARDEN: "Plant seeds; harvests stock the kitchen.",
    Room.FORGE: "Strike while the band glows; pieces make fittings for upgrades.",
    Room.LIBRARY: "Slide the blocks into order; solves make blueprints for upgrades.",
}


def opener(host: TaproomHost, room: Room) -> Callable[[], None]:
    """Return what opens ``room``'s game (only for rooms in :data:`PLAYABLE`)."""
    openers = {
        Room.GARDEN: host.open_garden,
        Room.FORGE: host.open_forge,
        Room.LIBRARY: host.open_library,
    }
    return openers[room]


class RoomCard(QFrame):
    """One room: built, or what it costs and a button to build it."""

    def __init__(self, host: TaproomHost, state: RoomState, parent: QWidget | None = None) -> None:
        """Show ``state``."""
        super().__init__(parent)
        self.host = host
        self.room = state.room
        self.setObjectName("roomCard")
        set_kind(self, built=state.built)
        colour = skill_colour(state.room.stat, host.colours)
        box = QVBoxLayout(self)
        box.setContentsMargins(16, 14, 16, 14)
        box.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(12)
        icon = QLabel(ROOM_ICONS[state.room])
        icon.setObjectName("roomIcon")
        icon.setFixedSize(ICON_SIZE, ICON_SIZE)
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setStyleSheet(f"background: {rgba(colour, 0.16)};")
        top.addWidget(icon)
        names = QVBoxLayout()
        names.setSpacing(2)
        name = QLabel(state.room.label)
        name.setObjectName("heading")
        names.addWidget(name)
        stat = QLabel(f"{state.room.stat.label} game")
        stat.setStyleSheet(f"color: {colour}; font-weight: 600;")
        names.addWidget(stat)
        top.addLayout(names, 1)
        box.addLayout(top)

        blurb = QLabel(state.room.blurb)
        blurb.setObjectName("small")
        blurb.setWordWrap(True)
        box.addWidget(blurb)
        box.addStretch(1)

        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        self.build: QPushButton | None = None
        self.enter: QPushButton | None = None
        if state.built:
            built = QLabel(BUILT)
            built.setObjectName("built")
            bottom.addWidget(built)
            bottom.addStretch(1)
            if state.room in PLAYABLE:
                self.enter = QPushButton("Enter ›")
                set_kind(self.enter, kind="primary", size="small")
                enter = opener(host, state.room)
                self.enter.clicked.connect(lambda _checked=False: enter())
                bottom.addWidget(self.enter)
        else:
            price = QLabel(coin_text(state.room.price))
            price.setObjectName("strong")
            bottom.addWidget(price)
            bottom.addStretch(1)
            self.build = QPushButton("Build")
            set_kind(self.build, kind="primary", size="small")
            self.build.setEnabled(state.reason is None)
            self.build.setToolTip(state.reason or f"Build the {state.room.label}.")
            self.build.clicked.connect(lambda _checked=False: self._build())
            bottom.addWidget(self.build)
        box.addLayout(bottom)
        built_text = PLAYABLE.get(state.room, GAME_COMING)
        self.reason = QLabel(built_text if state.built else state.reason or "")
        self.reason.setObjectName("faint")
        self.reason.setWordWrap(True)
        self.reason.setVisible(bool(self.reason.text()))
        box.addWidget(self.reason)

    def _build(self) -> None:
        if self.host.call(self._buy):
            self.host.say(f"The {self.room.label} is built.")

    def _buy(self) -> bool:
        self.host.book.taproom.buy(self.room)
        return True
