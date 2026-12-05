"""The Garden Shed on the computer: the wide layout drawn to fit, and clicks passed on.

The drawing is shared with the phone (:mod:`numbergoup.drawing.shed.draw`).
Clicks are passed on as a stand or a supply (right-click: put down what's in
hand).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QMouseEvent, QPainter, QPaintEvent
from PySide6.QtWidgets import QSizePolicy, QWidget

from numbergoup.drawing.fit import Fit
from numbergoup.drawing.shed.draw import draw
from numbergoup.drawing.shed.layout import WIDE, Tool
from numbergoup.games.shed.shed import Shed
from numbergoup.ui_qt.arcade.sketch import MARGIN, Sketch

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import Coloured


class ShedView(QWidget):
    """The shed, drawn to fit."""

    stand_clicked = Signal(int, bool)
    """A stand was clicked: its index, and whether with the second button."""
    tool_clicked = Signal(str)
    """A supply on the bench was clicked: its key."""
    put_down = Signal()
    """The second button was clicked away from the stands: put down what's in hand."""

    def __init__(self, host: Coloured, parent: QWidget | None = None) -> None:
        """Make an empty shed; :meth:`show_shed` fills it."""
        super().__init__(parent)
        self.host = host
        self.shed: Shed | None = None
        self.selected: int | None = None
        self.held: Tool | None = None
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(480, 360)

    def show_shed(self, shed: Shed) -> None:
        """Draw ``shed``."""
        self.shed = shed
        self.update()

    def fit(self) -> Fit:
        """Return how the shed's units sit on the view."""
        return Fit.of(WIDE.width, WIDE.height, self.width(), self.height(), MARGIN)

    # ----- input -----

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Pass on a click on a stand or a supply."""
        self.setFocus()
        at = self.fit().to_game(event.position().x(), event.position().y())
        alt = event.button() == Qt.MouseButton.RightButton
        index = WIDE.stand_at(at.x, at.y)
        tool = WIDE.tool_at(at.x, at.y)
        if index is not None:
            self.stand_clicked.emit(index, alt)
        elif tool is not None and not alt:
            self.tool_clicked.emit(tool.key)
        elif alt:
            self.put_down.emit()

    # ----- drawing -----

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        """Draw the shed (the drawing is shared: :mod:`numbergoup.drawing.shed.draw`)."""
        del event
        if self.shed is None:
            return
        painter = QPainter(self)
        try:
            sketch = Sketch(painter, self.fit(), self.host.colours)
            draw(sketch, self.shed, WIDE, self.selected, self.held)
        finally:
            painter.end()
