"""The Garden Shed's page: the way back, the shed, and how to tend it.

Pick up a supply from the bench and click pots to use it on them (it stays in
hand until put down, so a row of pots can be watered in turn). With empty
hands, a click looks at a pot, or harvests it once it's ripe. The shed grows in
real time, so the page looks again every second while it's open.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from numbergoup.games.cabinets import Cabinet
from numbergoup.games.shed.shed import HARVEST, Act
from numbergoup.palette import skill_colour
from numbergoup.ui_qt.shed.layout import TOOLS, Tool
from numbergoup.ui_qt.shed.view import ShedView
from numbergoup.ui_qt.style import set_kind
from numbergoup.wording.taproom import GAME_ICONS

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import ArcadeHost

LOOK_MS = 1000
CONTROLS = (
    "Click a supply to pick it up, then click pots to use it  ·  with empty hands, click a pot"
    " to look at it or harvest it  ·  right-click puts down  ·  Esc goes back"
)


class ShedPage(QWidget):
    """The Garden Shed, full size."""

    def __init__(self, host: ArcadeHost, parent: QWidget | None = None) -> None:
        """Build the page."""
        super().__init__(parent)
        self.host = host
        cabinet = Cabinet.SHED
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)

        top = QHBoxLayout()
        top.setSpacing(14)
        self.back = QPushButton("‹ The Taproom")
        set_kind(self.back, kind="secondary")
        self.back.setToolTip("Back to the Taproom (Esc)")
        self.back.clicked.connect(lambda _checked=False: host.close_game())
        top.addWidget(self.back)
        title = QLabel(f"{GAME_ICONS[cabinet]} {cabinet.label}")
        title.setObjectName("pageTitle")
        top.addWidget(title)
        stat = QLabel(f"{cabinet.stat.label} game")
        stat.setStyleSheet(f"color: {skill_colour(cabinet.stat, host.colours)}; font-weight: 600;")
        top.addWidget(stat)
        top.addStretch(1)
        outer.addLayout(top)

        self.view = ShedView(host)
        outer.addWidget(self.view, 1)
        self.controls = QLabel(CONTROLS)
        self.controls.setObjectName("faint")
        self.controls.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outer.addWidget(self.controls)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self.view.tool_clicked.connect(self.pick_up)
        self.view.stand_clicked.connect(self.use_on)
        self.view.put_down.connect(self.put_down)

    # ----- showing -----

    def opened(self) -> None:
        """Look at the shed, keep looking while the page is open, and take the keyboard."""
        self.refresh()
        self._timer.start(LOOK_MS)
        self.view.setFocus()

    @property
    def looking(self) -> bool:
        """Return whether it's looking at the shed every second (while it's open)."""
        return self._timer.isActive()

    def closing(self) -> None:
        """Stop looking (the page is leaving)."""
        self._timer.stop()

    def refresh(self) -> None:
        """Show the shed as it is now."""
        shed = self.host.call(self.host.book.shed.state)
        if shed is not None:
            self.view.show_shed(shed)

    # ----- tending -----

    def pick_up(self, key: str) -> None:
        """Pick up the supply ``key`` (or put it down if it's already in hand)."""
        held = self.view.held
        self.view.held = None if held is not None and held.key == key else _tool(key)
        self.view.update()

    def put_down(self) -> None:
        """Put down what's in hand."""
        self.view.held = None
        self.view.update()

    def use_on(self, index: int, alt: bool) -> None:
        """Use what's in hand on stand ``index``; with empty hands, look at it or harvest it."""
        self.view.selected = index
        held = self.view.held
        if alt:
            self.put_down()
            return
        shed = self.view.shed
        if held is not None:
            self._do(held.act(index))
        elif shed is not None and shed.pots[index].ripe:
            crop = shed.pots[index].crop
            if self._do(Act(HARVEST, index)) and crop is not None:
                self.host.say(f"Harvested a {crop.label.lower()}, and two of its seeds.")
        self.view.update()

    def _do(self, act: Act) -> bool:
        done = self.host.call(self.host.book.shed.act, act) is not None  # (a refusal is said)
        self.refresh()
        return done

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 - Qt's name
        """Go back to the Taproom on Esc."""
        if event.key() == Qt.Key.Key_Escape:
            self.host.close_game()
            event.accept()
        else:
            super().keyPressEvent(event)


def _tool(key: str) -> Tool | None:
    return next((tool for tool in TOOLS if tool.key == key), None)
