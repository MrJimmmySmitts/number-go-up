"""An upgrade in the Taproom: what it does, what it costs, and fitting it."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from numbergoup.games.upgrades import Upgrade
from numbergoup.service.taproom import UpgradeState
from numbergoup.ui_qt.games.taproom.look import (
    blueprints_text,
    coin_text,
    fittings_text,
    trophies_text,
    warmth_text,
)
from numbergoup.ui_qt.style import set_kind

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import TaproomHost

FITTED = "Fitted ✓"


def price_text(upgrade: Upgrade) -> str:
    """Return what ``upgrade`` costs, such as ``🪙 150  ·  🔩 6 fittings  ·  📜 3 blueprints``."""
    parts = [coin_text(upgrade.price), fittings_text(upgrade.fittings)]
    if upgrade.blueprints:
        parts.append(blueprints_text(upgrade.blueprints))
    if upgrade.trophies:
        parts.append(trophies_text(upgrade.trophies))
    if upgrade.warmth:
        parts.append(warmth_text(upgrade.warmth))
    return "  ·  ".join(parts)


class UpgradeCard(QFrame):
    """One upgrade: fitted, or what it costs and a button to fit it."""

    def __init__(
        self, host: TaproomHost, state: UpgradeState, parent: QWidget | None = None
    ) -> None:
        """Show ``state``."""
        super().__init__(parent)
        self.host = host
        self.upgrade = state.upgrade
        self.setObjectName("roomCard")
        set_kind(self, built=state.bought)
        box = QVBoxLayout(self)
        box.setContentsMargins(16, 12, 16, 12)
        box.setSpacing(6)
        name = QLabel(state.upgrade.label)
        name.setObjectName("strong")
        box.addWidget(name)
        blurb = QLabel(state.upgrade.blurb)
        blurb.setObjectName("small")
        blurb.setWordWrap(True)
        box.addWidget(blurb)
        box.addStretch(1)
        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        self.fit: QPushButton | None = None
        if state.bought:
            fitted = QLabel(FITTED)
            fitted.setObjectName("built")
            bottom.addWidget(fitted)
            bottom.addStretch(1)
        else:
            price = QLabel(price_text(state.upgrade))
            price.setObjectName("small")
            bottom.addWidget(price)
            bottom.addStretch(1)
            self.fit = QPushButton("Fit")
            set_kind(self.fit, kind="primary", size="small")
            self.fit.setEnabled(state.reason is None)
            self.fit.setToolTip(state.reason or f"Fit the {state.upgrade.label.lower()}.")
            self.fit.clicked.connect(lambda _checked=False: self._fit())
            bottom.addWidget(self.fit)
        box.addLayout(bottom)
        self.reason = QLabel("" if state.bought else state.reason or "")
        self.reason.setObjectName("faint")
        self.reason.setWordWrap(True)
        self.reason.setVisible(bool(self.reason.text()))
        box.addWidget(self.reason)

    def _fit(self) -> None:
        if self.host.call(self._buy):
            self.host.say(f"{self.upgrade.label} fitted: {self.upgrade.blurb}")

    def _buy(self) -> bool:
        self.host.book.taproom.upgrade(self.upgrade)
        return True
