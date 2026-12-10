"""The Greenhouse's page: the way back, and the Greenhouse's own panel to tend it.

The panel (the stands, the Supplies bench, and looking every second) is the
Greenhouse's, :class:`greenhouse.desktop.panel.GreenhousePanel`;
:class:`ShedHost` gives it what it needs from the app: the Greenhouse from the
profile's ledger, the character's level as the gardener's, tending it through
the book (a refusal is said), and the app's status line.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from greenhouse.desktop.panel import GreenhousePanel
from greenhouse.greenhouse import Act, Greenhouse
from greenhouse.words import CONTROLS
from PySide6.QtCore import Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget
from sketchkit.palette import Palette

from numbergoup.design import SPACE_M
from numbergoup.games.cabinets import Cabinet
from numbergoup.ui_qt.style import set_kind
from numbergoup.wording.arcade import GAME_ICONS

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import ArcadeHost


class ShedHost:
    """The Greenhouse's host on the computer: the book's Greenhouse and the app's status line."""

    def __init__(self, host: ArcadeHost) -> None:
        """Serve the panel from ``host``'s book."""
        self._host = host

    @property
    def colours(self) -> Palette:
        """The app's colours."""
        return self._host.colours

    def state(self) -> Greenhouse | None:
        """Return the Greenhouse as it is now (``None`` if it couldn't be read: that's said)."""
        return self._host.call(self._host.book.shed.state)

    def level(self) -> int:
        """Return the gardener's level: the character's (1 if it couldn't be read)."""
        return self._host.call(self._host.book.shed.level) or 1

    def tend(self, act: Act) -> bool:
        """Do ``act``; return whether it was done (a refusal is said)."""
        return self._host.call(self._host.book.shed.act, act) is not None

    def say(self, message: str) -> None:
        """Show ``message`` in the status line."""
        self._host.say(message)


class ShedPage(QWidget):
    """The Greenhouse, full size."""

    def __init__(self, host: ArcadeHost, parent: QWidget | None = None) -> None:
        """Build the page."""
        super().__init__(parent)
        self.host = host
        cabinet = Cabinet.SHED
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)

        top = QHBoxLayout()
        top.setSpacing(SPACE_M)
        self.back = QPushButton("‹ The Town Square")
        set_kind(self.back, kind="secondary")
        self.back.setToolTip("Back to the Town Square (Esc)")
        self.back.clicked.connect(lambda _checked=False: host.close_game())
        top.addWidget(self.back)
        title = QLabel(f"{GAME_ICONS[cabinet]} {cabinet.label}")
        title.setObjectName("pageTitle")
        top.addWidget(title)
        top.addStretch(1)
        outer.addLayout(top)

        self.panel = GreenhousePanel(ShedHost(host))
        self.panel.controls.setText(f"{CONTROLS}  ·  Esc goes back")
        outer.addWidget(self.panel, 1)

    def opened(self) -> None:
        """Look at the Greenhouse, keep looking while the page is open, and take the keyboard."""
        self.panel.opened()

    @property
    def looking(self) -> bool:
        """Return whether it's looking at the Greenhouse every second (while it's open)."""
        return self.panel.looking

    def closing(self) -> None:
        """Stop looking (the page is leaving)."""
        self.panel.closing()

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 - Qt's name
        """Go back to the Town Square on Esc."""
        if event.key() == Qt.Key.Key_Escape:
            self.host.close_game()
            event.accept()
        else:
            super().keyPressEvent(event)
