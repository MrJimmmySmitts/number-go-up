"""An open ring to click when something is done, drawn like a task card's orb.

A quest step isn't held like a task: one click ticks it off. The ring shows it's
still to do (a filled ✓ button read as already done); it brightens under the
pointer, and turns into the green tick when clicked, just before the step goes.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QEnterEvent, QPainter, QPaintEvent
from PySide6.QtWidgets import QAbstractButton, QWidget
from sketchkit.palette import Palette

from numbergoup.ui_qt.widgets.hold_orb import draw_orb

RING_SIZE = 24
"""Across, in px: a little bigger than a card's orb, as it's clicked, not held."""


class RingButton(QAbstractButton):
    """A clickable completion ring: empty until clicked, then the green tick."""

    def __init__(self, palette: Palette, colour: str, parent: QWidget | None = None) -> None:
        """Create the ring; ``colour`` is the ring's colour under the pointer."""
        super().__init__(parent)
        self._palette = palette
        self._colour = colour
        self._hovering = False
        self.done = False
        self.setFixedSize(RING_SIZE, RING_SIZE)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.clicked.connect(self._mark_done)  # first, so the tick shows before the step goes

    def _mark_done(self) -> None:
        """Show the tick once it's clicked."""
        self.done = True
        self.update()

    def enterEvent(self, event: QEnterEvent) -> None:  # noqa: N802 - Qt's name
        """Brighten the ring under the pointer."""
        self._hovering = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event: object) -> None:  # noqa: N802 - Qt's name
        """Dim the ring again."""
        self._hovering = False
        self.update()
        super().leaveEvent(event)  # type: ignore[arg-type]

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        """Draw the ring, or the tick once clicked."""
        hovering = self._hovering or self.hasFocus()
        draw_orb(
            QPainter(self),
            self.width(),
            self._palette,
            self._colour,
            done=self.done,
            hovering=hovering,
        )
