"""Locked panels can be looked at, not changed: clicks and typing in them are held back.

One :class:`ViewOnly` filter watches the whole app. Inside a locked panel it drops
mouse presses, double-clicks, typing, context menus and drops; scrolling (the
wheel and scroll bars) and tooltips still work, so what's there can be read.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import QApplication, QScrollBar, QWidget

HELD_BACK = frozenset(
    {
        QEvent.Type.MouseButtonPress,
        QEvent.Type.MouseButtonRelease,
        QEvent.Type.MouseButtonDblClick,
        QEvent.Type.KeyPress,
        QEvent.Type.KeyRelease,
        QEvent.Type.ContextMenu,
        QEvent.Type.DragEnter,
        QEvent.Type.Drop,
    }
)


class ViewOnly(QObject):
    """Holds back clicks and typing in the panels it's told are locked."""

    def __init__(self) -> None:
        """Start watching the app (nothing is locked yet)."""
        super().__init__()
        self._locked: list[QWidget] = []
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)

    def set_locked(self, panel: QWidget, locked: bool) -> None:
        """Lock (or unlock) ``panel`` and everything in it."""
        if locked and panel not in self._locked:
            self._locked.append(panel)
            panel.clearFocus()
        elif not locked and panel in self._locked:
            self._locked.remove(panel)

    def is_locked(self, widget: QWidget) -> bool:
        """Return whether ``widget`` is in a locked panel."""
        return any(panel is widget or panel.isAncestorOf(widget) for panel in self._locked)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802 - Qt's name
        """Drop a click or key press inside a locked panel, unless it's on a scroll bar."""
        if not self._locked or event.type() not in HELD_BACK:
            return False
        if not isinstance(watched, QWidget) or not self.is_locked(watched):
            return False
        return not _on_scroll_bar(watched)


def _on_scroll_bar(widget: QWidget) -> bool:
    """Return whether ``widget`` is a scroll bar, or inside one."""
    current: QWidget | None = widget
    while current is not None:
        if isinstance(current, QScrollBar):
            return True
        current = current.parentWidget()
    return False
