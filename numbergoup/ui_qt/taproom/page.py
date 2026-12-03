"""The full Taproom page: coin, takings, the Tavern's tier and its rooms.

It takes the place of the Tavern's panels (below the title bar) until Back or Esc.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from numbergoup.games.taproom import HEARTH_LEVELS_PER_ROOM
from numbergoup.service.taproom import TaproomState
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.taproom.look import TAVERN_ICON, coin_text, rate_text, tier_text
from numbergoup.ui_qt.taproom.room_card import RoomCard
from numbergoup.ui_qt.taproom.takings import TakingsBox

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import TaproomHost

ROOM_COLUMNS = 3
TICK_MS = 30_000


class TaproomPage(QWidget):
    """The Taproom, full size."""

    def __init__(self, host: TaproomHost, parent: QWidget | None = None) -> None:
        """Build the page; call :meth:`refresh` when it's shown or coin changes."""
        super().__init__(parent)
        self.host = host
        self.cards: list[RoomCard] = []
        self._rooms_shown: tuple[object, ...] = ()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(14)

        top = QHBoxLayout()
        top.setSpacing(14)
        self.back = QPushButton("‹ The Tavern")
        set_kind(self.back, kind="secondary")
        self.back.setToolTip("Back to the Tavern's panels (Esc)")
        self.back.clicked.connect(lambda _checked=False: host.close_taproom())
        top.addWidget(self.back)
        title = QLabel(f"{TAVERN_ICON} The Taproom")
        title.setObjectName("pageTitle")
        top.addWidget(title)
        top.addStretch(1)
        outer.addLayout(top)

        summary = QFrame()
        summary.setObjectName("card")
        row = QHBoxLayout(summary)
        row.setContentsMargins(22, 16, 22, 16)
        row.setSpacing(28)
        coin_box = QVBoxLayout()
        coin_box.setSpacing(2)
        self.coin = QLabel("")
        self.coin.setObjectName("coinCount")
        coin_box.addWidget(self.coin)
        earned = QLabel("coin · finished tasks and takings earn it")
        earned.setObjectName("faint")
        coin_box.addWidget(earned)
        row.addLayout(coin_box)
        tier_box = QVBoxLayout()
        tier_box.setSpacing(2)
        self.tier = QLabel("")
        self.tier.setObjectName("strong")
        tier_box.addWidget(self.tier)
        self.rate = QLabel("")
        self.rate.setObjectName("small")
        tier_box.addWidget(self.rate)
        tier_box.addStretch(1)
        row.addLayout(tier_box, 1)
        self.takings = TakingsBox(host)
        self.takings.setMinimumWidth(320)
        row.addWidget(self.takings)
        outer.addWidget(summary)

        rooms_head = QHBoxLayout()
        heading = QLabel("Rooms")
        heading.setObjectName("heading")
        rooms_head.addWidget(heading)
        self.space = QLabel("")
        self.space.setObjectName("faint")
        rooms_head.addWidget(self.space)
        rooms_head.addStretch(1)
        outer.addLayout(rooms_head)

        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        inner.setObjectName("galleryInner")
        self._grid = QGridLayout(inner)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setSpacing(14)
        self._grid.setAlignment(Qt.AlignmentFlag.AlignTop)  # cards keep their height
        for column in range(ROOM_COLUMNS):
            self._grid.setColumnStretch(column, 1)
        scroll.setWidget(inner)
        outer.addWidget(scroll, 1)

        QShortcut(QKeySequence(Qt.Key.Key_Escape), self, host.close_taproom)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(TICK_MS)

    def refresh(self) -> None:
        """Show the latest coin, takings and rooms."""
        state = self.host.call(self.host.book.taproom.state)
        if state is None:
            return
        self.coin.setText(coin_text(state.coin))
        self.tier.setText(tier_text(state))
        self.rate.setText(
            f"Takings: {rate_text(state)}, up to {coin_text(state.cap)} while you're away."
            " Each room adds more."
        )
        self.takings.show_state(state)
        self.space.setText(self._space_text(state))
        self._show_rooms(state)

    @staticmethod
    def _space_text(state: TaproomState) -> str:
        built = f"{state.built} of {len(state.rooms)} built"
        if state.space >= len(state.rooms):
            return f"{built}  ·  space for every room"
        return (
            f"{built}  ·  space for {state.space} now (Hearth level {state.hearth_level});"
            f" one more every {HEARTH_LEVELS_PER_ROOM} Hearth levels"
        )

    def _show_rooms(self, state: TaproomState) -> None:
        if state.rooms == self._rooms_shown:
            return  # unchanged: keep the cards (and whatever the pointer is over)
        self._rooms_shown = state.rooms
        for card in self.cards:
            card.deleteLater()
        self.cards = [RoomCard(self.host, room) for room in state.rooms]
        for index, card in enumerate(self.cards):
            self._grid.addWidget(card, index // ROOM_COLUMNS, index % ROOM_COLUMNS)
