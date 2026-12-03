"""The full Taproom page: coin, takings, the Tavern's tier, its rooms and upgrades.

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

from numbergoup.games.taproom import Room
from numbergoup.service.taproom import TaproomState
from numbergoup.ui_qt.games.taproom.look import (
    TAVERN_ICON,
    blessing_text,
    blueprints_text,
    coin_text,
    fittings_text,
    rate_text,
    tier_text,
    trophies_text,
    warmth_text,
)
from numbergoup.ui_qt.games.taproom.room_card import RoomCard
from numbergoup.ui_qt.games.taproom.takings import TakingsBox
from numbergoup.ui_qt.games.taproom.upgrade_card import UpgradeCard
from numbergoup.ui_qt.style import set_kind

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import TaproomHost

ROOM_COLUMNS = 3
UPGRADE_COLUMNS = 4
TICK_MS = 30_000


class TaproomPage(QWidget):
    """The Taproom, full size."""

    def __init__(self, host: TaproomHost, parent: QWidget | None = None) -> None:
        """Build the page; call :meth:`refresh` when it's shown or coin changes."""
        super().__init__(parent)
        self.host = host
        self.upgrade_cards: list[UpgradeCard] = []
        self._upgrades_shown: tuple[object, ...] = ()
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
        self.fittings = QLabel("")
        self.fittings.setObjectName("small")
        coin_box.addWidget(self.fittings)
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

        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        inner.setObjectName("galleryInner")
        content = QVBoxLayout(inner)
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(12)
        rooms_note = QLabel("every room is open: Enter one to play its game")
        content.addLayout(self._heading("Rooms", rooms_note))
        self._grid = self._card_grid(ROOM_COLUMNS)
        content.addLayout(self._grid)
        self.cards = [RoomCard(host, room) for room in Room]
        for index, card in enumerate(self.cards):
            self._grid.addWidget(card, index // ROOM_COLUMNS, index % ROOM_COLUMNS)
        self.upgrades_note = QLabel("")
        content.addSpacing(8)
        content.addLayout(self._heading("Upgrades", self.upgrades_note))
        self._upgrade_grid = self._card_grid(UPGRADE_COLUMNS)
        content.addLayout(self._upgrade_grid)
        content.addStretch(1)
        scroll.setWidget(inner)
        outer.addWidget(scroll, 1)

        QShortcut(QKeySequence(Qt.Key.Key_Escape), self, host.close_taproom)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(TICK_MS)

    @staticmethod
    def _heading(text: str, note: QLabel) -> QHBoxLayout:
        row = QHBoxLayout()
        heading = QLabel(text)
        heading.setObjectName("heading")
        row.addWidget(heading)
        note.setObjectName("faint")
        row.addWidget(note)
        row.addStretch(1)
        return row

    @staticmethod
    def _card_grid(columns: int) -> QGridLayout:
        grid = QGridLayout()
        grid.setSpacing(14)
        grid.setAlignment(Qt.AlignmentFlag.AlignTop)  # cards keep their height
        for column in range(columns):
            grid.setColumnStretch(column, 1)
        return grid

    def opened(self) -> None:
        """Show the latest, now the page is in view."""
        self.refresh()
        self.back.setFocus()

    def refresh(self) -> None:
        """Show the latest coin, takings, rooms and upgrades."""
        state = self.host.call(self.host.book.taproom.state)
        if state is None:
            return
        self.coin.setText(coin_text(state.coin))
        self.fittings.setText(
            f"{fittings_text(state.fittings)} from the Forge"
            f"  ·  {blueprints_text(state.blueprints)} from the Library"
            f"  ·  {trophies_text(state.trophies)} from the board"
            f"  ·  {warmth_text(state.warmth)} from the hearth"
        )
        self.tier.setText(tier_text(state))
        blessed = blessing_text(state)
        self.rate.setText(
            f"Takings: {rate_text(state)}, up to {coin_text(state.cap)} while you're away."
            + (f" The stars bless it: {blessed}." if blessed else " Upgrades raise it.")
        )
        self.takings.show_state(state)
        self.upgrades_note.setText("paid for with coin and what the games make")
        self._show_upgrades(state)

    def _show_upgrades(self, state: TaproomState) -> None:
        if state.upgrades == self._upgrades_shown:
            return
        self._upgrades_shown = state.upgrades
        for card in self.upgrade_cards:
            card.deleteLater()
        self.upgrade_cards = [UpgradeCard(self.host, upgrade) for upgrade in state.upgrades]
        for index, card in enumerate(self.upgrade_cards):
            self._upgrade_grid.addWidget(card, index // UPGRADE_COLUMNS, index % UPGRADE_COLUMNS)
