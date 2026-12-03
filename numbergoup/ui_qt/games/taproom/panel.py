"""The Taproom's Tavern panel: coin, the takings waiting, Collect, and a way in."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from numbergoup.ui_qt.games.garden.look import GARDEN_ICON
from numbergoup.ui_qt.games.taproom.look import TAVERN_ICON, coin_text, rate_text
from numbergoup.ui_qt.games.taproom.takings import TakingsBox
from numbergoup.ui_qt.style import set_kind

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import TaproomHost

TICK_MS = 30_000  # takings fill while it's open


class TaproomPanel(QFrame):
    """The compact Taproom, for the Tavern's grid."""

    def __init__(self, host: TaproomHost, parent: QWidget | None = None) -> None:
        """Build the panel; it refreshes itself as takings fill."""
        super().__init__(parent)
        self.host = host
        self.setObjectName("card")
        box = QVBoxLayout(self)
        box.setContentsMargins(18, 12, 18, 12)
        box.setSpacing(8)
        top = QHBoxLayout()
        top.setSpacing(8)
        heading = QLabel(f"{TAVERN_ICON} Taproom")
        heading.setObjectName("heading")
        top.addWidget(heading)
        self._subtitle = QLabel("")
        self._subtitle.setObjectName("faint")
        top.addWidget(self._subtitle)
        top.addStretch(1)
        self.open = QPushButton("Open ›")
        set_kind(self.open, kind="secondary", size="small")
        self.open.clicked.connect(lambda _checked=False: host.open_taproom())
        top.addWidget(self.open)
        box.addLayout(top)

        body = QHBoxLayout()
        body.setSpacing(16)
        self.coin = QLabel("")
        self.coin.setObjectName("coinCount")
        body.addWidget(self.coin)
        self.takings = TakingsBox(host)
        body.addWidget(self.takings, 1)
        box.addLayout(body, 1)
        self.garden = QPushButton("")
        set_kind(self.garden, kind="link")
        self.garden.clicked.connect(lambda _checked=False: host.open_garden())
        self.garden.hide()
        box.addWidget(self.garden)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(TICK_MS)
        self.refresh()

    def fit_to(self, *, short: bool, narrow: bool) -> None:
        """Show the compact form when the panel is one row tall or one column wide."""
        del short  # it fits one row
        self._subtitle.setVisible(not narrow)
        self.takings.set_compact(narrow)

    def refresh(self) -> None:
        """Show the latest coin and takings."""
        state = self.host.call(self.host.book.taproom.state)
        if state is None:
            return
        self.coin.setText(coin_text(state.coin))
        self.coin.setToolTip("Coin to spend in the Taproom: tasks and takings earn it.")
        self._subtitle.setText(f"{state.tier.label}  ·  {rate_text(state)}")
        self.takings.show_state(state)
        self._show_garden()

    def _show_garden(self) -> None:
        garden = self.host.call(self.host.book.garden.state)
        if garden is None or not garden.built:
            self.garden.hide()
            return
        if garden.ready:
            text = f"{GARDEN_ICON} {garden.ready} ready to harvest ›"
        elif garden.growing:
            text = f"{GARDEN_ICON} {garden.growing} growing ›"
        else:
            text = f"{GARDEN_ICON} Garden: plots ready to plant ›"
        self.garden.setText(text)
        self.garden.show()
