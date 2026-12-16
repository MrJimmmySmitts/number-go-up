"""Mini view's own frame: moved by its top bar, resized by its edges (Qt).

Mini view has no title bar from the system, so Windows' Snap doesn't stretch it to
half the screen when it nears an edge: it docks there itself instead
(:mod:`numbergoup.domain.window_place`). :class:`BarDrag` moves the window while its
top bar is dragged and reports where it was let go; :class:`EdgeGrips` are thin
strips along its sides and foot that resize it.

On Windows and X11 the app moves and resizes the window itself. Wayland doesn't let
an app move its own window, so there the desktop does both (Qt's ``startSystemMove``
and ``startSystemResize``), and the window doesn't dock.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QWidget

from numbergoup.design import SPACE_S
from numbergoup.ui_qt.display import on_wayland

GRIP = SPACE_S
"""How wide the strips are that resize the window from its edges."""

_LEFT, _RIGHT, _BOTTOM = Qt.Edge.LeftEdge, Qt.Edge.RightEdge, Qt.Edge.BottomEdge


class BarDrag(QObject):
    """Moves a frameless window while its bar is dragged; ``dropped`` runs when it's let go."""

    def __init__(self, window: QWidget, bar: QWidget, dropped: Callable[[], object]) -> None:
        """Drag ``window`` by ``bar`` (a press on a button in it still clicks the button)."""
        super().__init__(bar)
        self._window = window
        self._dropped = dropped
        self._grab: QPoint | None = None
        bar.installEventFilter(self)

    def eventFilter(self, _watched: QObject, event: QEvent) -> bool:  # noqa: N802 - Qt's name
        """Turn presses, moves and releases on the bar into moving the window."""
        if not isinstance(event, QMouseEvent):
            return False
        point = event.globalPosition().toPoint()
        kind = event.type()
        if kind == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
            handle = self._window.windowHandle()
            if on_wayland() and handle is not None:
                handle.startSystemMove()  # the desktop moves it; nothing to dock
                return True
            self._grab = point - self._window.frameGeometry().topLeft()
            return True
        if kind == QEvent.Type.MouseMove and self._grab is not None:
            self._window.move(point - self._grab)
            return True
        if kind == QEvent.Type.MouseButtonRelease and self._grab is not None:
            self._grab = None
            self._dropped()
            return True
        return False


class _Grip(QWidget):
    """A thin strip on an edge (or a corner) that resizes the window when dragged."""

    def __init__(self, window: QWidget, edges: Qt.Edge, done: Callable[[], object]) -> None:
        super().__init__(window)
        self._window = window
        self.edges = edges
        self._done = done
        self._start: tuple[QPoint, QRect] | None = None
        horizontal = bool(edges & (_LEFT | _RIGHT))
        if horizontal and edges & _BOTTOM:
            shape = Qt.CursorShape
            self.setCursor(shape.SizeBDiagCursor if edges & _LEFT else shape.SizeFDiagCursor)
        elif horizontal:
            self.setCursor(Qt.CursorShape.SizeHorCursor)
        else:
            self.setCursor(Qt.CursorShape.SizeVerCursor)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Start resizing (on Wayland, the desktop resizes it)."""
        if event.button() != Qt.MouseButton.LeftButton:
            return
        handle = self._window.windowHandle()
        if on_wayland() and handle is not None:
            handle.startSystemResize(self.edges)
            return
        self._start = (event.globalPosition().toPoint(), self._window.geometry())

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Resize from the edges dragged, keeping the opposite edges where they are."""
        if self._start is None:
            return
        origin, start = self._start
        moved = event.globalPosition().toPoint() - origin
        least = self._window.minimumSize()
        rect = QRect(start)
        if self.edges & _RIGHT:
            rect.setWidth(max(start.width() + moved.x(), least.width()))
        if self.edges & _LEFT:
            width = max(start.width() - moved.x(), least.width())
            rect.setLeft(start.right() - width + 1)
        if self.edges & _BOTTOM:
            rect.setHeight(max(start.height() + moved.y(), least.height()))
        self._window.setGeometry(rect)

    def mouseReleaseEvent(self, _event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Finish resizing."""
        if self._start is not None:
            self._start = None
            self._done()


class EdgeGrips:
    """The strips along a frameless window's sides and foot that resize it."""

    def __init__(self, window: QWidget, done: Callable[[], object]) -> None:
        """Put strips on ``window``'s left, right and bottom edges and corners."""
        self._window = window
        self.grips = [
            _Grip(window, edges, done)
            for edges in (_LEFT, _RIGHT, _BOTTOM, _LEFT | _BOTTOM, _RIGHT | _BOTTOM)
        ]

    def place(self) -> None:
        """Lay the strips along the window's edges, above everything in it."""
        width, height = self._window.width(), self._window.height()
        for grip in self.grips:
            edges = grip.edges
            if edges == _LEFT:
                grip.setGeometry(0, 0, GRIP, height - GRIP)
            elif edges == _RIGHT:
                grip.setGeometry(width - GRIP, 0, GRIP, height - GRIP)
            elif edges == _BOTTOM:
                grip.setGeometry(GRIP, height - GRIP, width - 2 * GRIP, GRIP)
            elif edges & _LEFT:
                grip.setGeometry(0, height - GRIP, GRIP, GRIP)
            else:
                grip.setGeometry(width - GRIP, height - GRIP, GRIP, GRIP)
            grip.raise_()
