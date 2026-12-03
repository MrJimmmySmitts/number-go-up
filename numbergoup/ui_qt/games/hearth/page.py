"""The hearth fire's page: the fire, how long it has left, and stoking it.

It's opened from the Taproom (the Hearth card) and goes back there with Back or
Esc. Stoke (or Space) tops the fire up; it burns down by itself while you're
away, making warmth.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from numbergoup.ui_qt.games.hearth.look import HEARTH_ICON, OUT_ICON, fire_text, level_text
from numbergoup.ui_qt.games.taproom.look import duration_text, warmth_text
from numbergoup.ui_qt.style import set_kind

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import HearthHost

TICK_MS = 30_000
BAR_STEPS = 1000
FIRE_SIZE = 96


class HearthPage(QWidget):
    """The hearth fire, full size."""

    def __init__(self, host: HearthHost, parent: QWidget | None = None) -> None:
        """Build the page; call :meth:`refresh` when it's shown or the fire changes."""
        super().__init__(parent)
        self.host = host
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(14)

        top = QHBoxLayout()
        top.setSpacing(14)
        self.back = QPushButton("‹ The Taproom")
        set_kind(self.back, kind="secondary")
        self.back.setToolTip("Back to the Taproom (Esc)")
        self.back.clicked.connect(lambda _checked=False: host.close_hearth())
        top.addWidget(self.back)
        title = QLabel(f"{HEARTH_ICON} The hearth")
        title.setObjectName("pageTitle")
        top.addWidget(title)
        top.addStretch(1)
        self.warmth = QLabel("")
        self.warmth.setObjectName("strong")
        top.addWidget(self.warmth)
        outer.addLayout(top)

        card = QFrame()
        card.setObjectName("card")
        box = QVBoxLayout(card)
        box.setContentsMargins(28, 22, 28, 22)
        box.setSpacing(12)
        self.level = QLabel("")
        self.level.setObjectName("small")
        box.addWidget(self.level)
        self.fire = QLabel(HEARTH_ICON)
        self.fire.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.fire.setStyleSheet(f"font-size: {FIRE_SIZE}px;")
        box.addWidget(self.fire)
        self.status = QLabel("")
        self.status.setObjectName("heading")
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box.addWidget(self.status)
        self.bar = QProgressBar()
        self.bar.setObjectName("takings")
        self.bar.setRange(0, BAR_STEPS)
        self.bar.setTextVisible(False)
        box.addWidget(self.bar)
        row = QHBoxLayout()
        row.addStretch(1)
        self.stoke_button = QPushButton("Stoke the fire (Space)")
        set_kind(self.stoke_button, kind="primary")
        self.stoke_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.stoke_button.clicked.connect(lambda _checked=False: self.stoke())
        row.addWidget(self.stoke_button)
        row.addStretch(1)
        box.addLayout(row)
        outer.addWidget(card)
        hint = QLabel(
            "Stoke the fire whenever you like: it burns down by itself, making warmth while"
            " it's lit, and nothing is lost when it goes out. Warmth pays for the Taproom's"
            " cosy upgrades. Hearth makes the fire burn longer and give more warmth."
        )
        hint.setObjectName("faint")
        hint.setWordWrap(True)
        outer.addWidget(hint)
        outer.addStretch(1)

        QShortcut(QKeySequence(Qt.Key.Key_Escape), self, host.close_hearth)
        QShortcut(QKeySequence(Qt.Key.Key_Space), self, self.stoke)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(TICK_MS)

    def stoke(self) -> None:
        """Top the fire up."""
        burns = self.host.call(self.host.book.hearth.stoke)
        if burns is not None:
            self.host.say(f"The fire is stoked: it burns for {duration_text(burns)}.")
            self.refresh()

    def opened(self) -> None:
        """Show the latest, now the page is in view (it takes the focus, for Space)."""
        self.refresh()
        self.setFocus()

    def refresh(self) -> None:
        """Show the fire as it is now, and the warmth to spend."""
        state = self.host.call(self.host.book.hearth.state)
        if state is None:
            return
        self.warmth.setText(warmth_text(state.warmth))
        self.level.setText(level_text(state))
        self.fire.setText(HEARTH_ICON if state.burning else OUT_ICON)
        self.status.setText(fire_text(state))
        self.bar.setValue(round(state.fraction * BAR_STEPS))
