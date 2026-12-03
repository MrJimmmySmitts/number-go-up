"""One panel in the Tavern's grid, with the cover Unlock Mode puts over it.

In Unlock Mode the cover hides the panel's own controls (so nothing is done by
accident) and offers a drag handle and a size picker. The slot only reports
what the user does; :class:`~numbergoup.ui_qt.tavern.arranger.Arranger`
decides what happens.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QMouseEvent, QResizeEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QMenu, QPushButton, QVBoxLayout, QWidget

from numbergoup.tavern import PanelKind, Size
from numbergoup.ui_qt.style import set_kind

DRAG_THRESHOLD = 6

SizeChoices = Callable[[PanelKind], list[tuple[Size, bool]]]
"""The sizes a panel may take now: each with whether there's room for it."""


class UnlockCover(QFrame):
    """The cover over a panel in Unlock Mode: drag it to move, pick a size from its button."""

    drag_started = Signal(QPoint)
    drag_moved = Signal(QPoint)
    drag_ended = Signal(QPoint)

    def __init__(self, kind: PanelKind, choices: SizeChoices, parent: QWidget) -> None:
        """Cover ``parent``; ``choices`` lists the sizes when the picker opens."""
        super().__init__(parent)
        self.kind = kind
        self._choices = choices
        self._pressed: QPoint | None = None
        self._dragging = False
        self._current: Size | None = None
        self.setObjectName("unlockOverlay")
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        box = QHBoxLayout(self)  # in a row, so it fits a banner too
        box.setContentsMargins(12, 8, 12, 8)
        box.setSpacing(12)
        box.addStretch(1)
        for text, name in (("⠿", "unlockHandle"), (kind.label, "unlockName")):
            label = QLabel(text)
            label.setObjectName(name)
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            box.addWidget(label)
        self.size_button = QPushButton("")
        self.size_button.setCursor(Qt.CursorShape.PointingHandCursor)
        set_kind(self.size_button, kind="picker")
        self.size_menu = QMenu(self.size_button)
        self.size_menu.aboutToShow.connect(self._fill_menu)
        self.size_button.setMenu(self.size_menu)
        box.addWidget(self.size_button, alignment=Qt.AlignmentFlag.AlignVCenter)
        box.addStretch(1)
        self.on_size: Callable[[Size], None] = lambda _size: None
        self.hide()

    def show_size(self, size: Size) -> None:
        """Label the picker with the panel's current size."""
        self.size_button.setText(f"Size: {size.label}")
        self._current = size

    def _fill_menu(self) -> None:
        self.size_menu.clear()
        for size, room in self._choices(self.kind):
            action = self.size_menu.addAction(f"{size.label}  ({size.columns} × {size.rows})")
            action.setCheckable(True)
            action.setChecked(size is self._current)
            action.setEnabled(room or size is self._current)
            action.triggered.connect(lambda _checked=False, chosen=size: self.on_size(chosen))

    # ----- dragging -----

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        if event.button() == Qt.MouseButton.LeftButton:
            self._pressed = event.globalPosition().toPoint()
            self._dragging = False
        event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        if self._pressed is None:
            return
        point = event.globalPosition().toPoint()
        if not self._dragging:
            if (point - self._pressed).manhattanLength() < DRAG_THRESHOLD:
                return
            self._dragging = True
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.drag_started.emit(self._pressed)
        self.drag_moved.emit(point)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        dragging, self._dragging, self._pressed = self._dragging, False, None
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        if dragging:
            self.drag_ended.emit(event.globalPosition().toPoint())


class PanelSlot(QWidget):
    """Holds one panel; covers it while Unlock Mode is on."""

    def __init__(self, kind: PanelKind, panel: QWidget, choices: SizeChoices) -> None:
        """Hold ``panel`` (a ``kind``)."""
        super().__init__()
        self.kind = kind
        self.panel = panel
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(panel)
        self.setSizePolicy(panel.sizePolicy())  # a panel that won't grow keeps its row short
        self.cover = UnlockCover(kind, choices, self)

    def set_unlocked(self, on: bool, size: Size | None = None) -> None:
        """Show or hide the cover (labelled with ``size``)."""
        if size is not None:
            self.cover.show_size(size)
        self.cover.setVisible(on)
        if on:
            self.cover.setGeometry(self.rect())
            self.cover.raise_()

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt's name
        super().resizeEvent(event)
        self.cover.setGeometry(self.rect())
