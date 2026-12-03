"""The takings box: what's waiting, a bar filling to the cap, and Collect.

Shared by the Taproom panel and the Taproom page.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtWidgets import QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout, QWidget

from numbergoup.service.taproom import TaproomState
from numbergoup.ui_qt.games.taproom.look import coin_text, takings_text
from numbergoup.ui_qt.style import set_kind

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import TaproomHost

BAR_STEPS = 1000


class TakingsBox(QWidget):
    """The Taproom's takings, and a button to collect them."""

    def __init__(self, host: TaproomHost, parent: QWidget | None = None) -> None:
        """Build the box; call :meth:`show_state` to fill it in."""
        super().__init__(parent)
        self.host = host
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(6)
        self.text = QLabel("")
        self.text.setObjectName("small")
        box.addWidget(self.text)
        self.bar = QProgressBar()
        self.bar.setObjectName("takings")
        self.bar.setRange(0, BAR_STEPS)
        self.bar.setTextVisible(False)
        box.addWidget(self.bar)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.addStretch(1)
        self.collect = QPushButton("Collect")
        set_kind(self.collect, kind="primary", size="small")
        self.collect.clicked.connect(lambda _checked=False: self._collect())
        row.addWidget(self.collect)
        box.addLayout(row)

    def set_compact(self, compact: bool) -> None:
        """Leave out the words (when there's little room)."""
        self.text.setVisible(not compact)

    def show_state(self, state: TaproomState) -> None:
        """Show ``state``'s takings."""
        self.text.setText(takings_text(state))
        self.bar.setValue(round(state.fraction * BAR_STEPS))
        self.collect.setText(f"Collect {coin_text(state.waiting)}" if state.waiting else "Collect")
        self.collect.setEnabled(state.waiting > 0)
        self.collect.setToolTip(takings_text(state))

    def _collect(self) -> None:
        amount = self.host.call(self.host.book.taproom.collect)
        if amount:
            self.host.say(f"Collected {coin_text(amount)} from the Taproom.")
