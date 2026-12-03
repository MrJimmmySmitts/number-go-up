"""A row of cards that scrolls sideways: drag it, use the mouse wheel, or the arrows (Qt)."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QScrollArea, QWidget

CARD_WIDTH = 176
DRAG_THRESHOLD = 8
GLIDE_MS = 220
WHEEL_STEP = 150


class Gallery(QScrollArea):
    """A sideways-scrolling row. Add cards with :meth:`add`; they keep a fixed width."""

    def __init__(self, parent: QWidget | None = None) -> None:
        """Create an empty row."""
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.viewport().setAutoFillBackground(False)
        self.inner = QWidget()
        self.inner.setObjectName("galleryInner")
        self._row = QHBoxLayout(self.inner)
        self._row.setContentsMargins(0, 0, 0, 0)
        self._row.setSpacing(8)
        self._row.addStretch(1)
        self.setWidget(self.inner)
        self._press_x: float | None = None
        self._press_left = 0
        self.dragging = False
        bar = self.horizontalScrollBar()
        self._glide = QPropertyAnimation(bar, b"value", self)
        self._glide.setDuration(GLIDE_MS)
        self._glide.setEasingCurve(QEasingCurve.Type.OutCubic)

    # ----- contents -----

    def add(self, widget: QWidget, *, card: bool = True) -> None:
        """Add ``widget`` at the end of the row (cards get the standard width)."""
        if card:
            widget.setFixedWidth(CARD_WIDTH)
        self._row.insertWidget(self._row.count() - 1, widget)  # before the trailing stretch
        # Never shorter than its cards: a panel too small to show them whole is refused.
        need = max(widget.minimumHeight(), widget.minimumSizeHint().height())
        self.setMinimumHeight(max(self.minimumHeight(), need))

    def clear(self) -> None:
        """Remove everything from the row."""
        while self._row.count() > 1:
            item = self._row.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.hide()
                widget.deleteLater()

    def widgets(self) -> list[QWidget]:
        """Return what's in the row, in order."""
        found = []
        for index in range(self._row.count()):
            item = self._row.itemAt(index)
            widget = item.widget() if item is not None else None
            if widget is not None:
                found.append(widget)
        return found

    # ----- scrolling -----

    @property
    def left(self) -> int:
        """Return how far the row is scrolled, in pixels."""
        return self.horizontalScrollBar().value()

    def set_left(self, pixels: int) -> None:
        """Scroll to ``pixels`` from the start (clamped)."""
        self._glide.stop()
        self.horizontalScrollBar().setValue(pixels)

    def scroll_by(self, pixels: float) -> None:
        """Glide by ``pixels`` (negative goes back)."""
        bar = self.horizontalScrollBar()
        start = bar.value()
        target = max(bar.minimum(), min(int(start + pixels), bar.maximum()))
        self._glide.stop()
        self._glide.setStartValue(start)
        self._glide.setEndValue(target)
        self._glide.start()

    def page(self, direction: int) -> None:
        """Glide about one view-width forward (``1``) or back (``-1``)."""
        self.scroll_by(direction * max(self.viewport().width() * 0.85, 120))

    def wheelEvent(self, event: QWheelEvent) -> None:  # noqa: N802 - Qt's name
        """Scroll sideways with the mouse wheel."""
        delta = event.angleDelta()
        steps = (delta.y() or delta.x()) / 120
        if steps:
            self.scroll_by(-steps * WHEEL_STEP)
        event.accept()

    # ----- dragging (cards pass their mouse events here) -----

    def press(self, global_x: float) -> None:
        """Remember where a possible drag started."""
        self._glide.stop()
        self._press_x = global_x
        self._press_left = self.left
        self.dragging = False

    def drag(self, global_x: float) -> bool:
        """Follow the pointer once it has moved far enough; return whether dragging."""
        if self._press_x is None:
            return False
        moved = global_x - self._press_x
        if not self.dragging and abs(moved) >= DRAG_THRESHOLD:
            self.dragging = True
        if self.dragging:
            self.horizontalScrollBar().setValue(int(self._press_left - moved))
        return self.dragging

    def release(self) -> bool:
        """End a press; return whether it was a drag."""
        was_dragging = self.dragging
        self._press_x = None
        self.dragging = False
        return was_dragging
