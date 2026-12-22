"""A menu's hidden action: there for testing, shown only once its key is pressed.

Nothing in the menu says it's there. It's hidden again the next time the menu opens.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QAction, QKeyEvent
from PySide6.QtWidgets import QMenu


class HiddenAction(QObject):
    """An action of ``menu`` that ``key`` shows while the menu is open."""

    def __init__(self, menu: QMenu, key: Qt.Key, text: str, act: Callable[[], None]) -> None:
        """Add the action to the end of ``menu`` so far, hidden; triggered, it calls ``act``."""
        super().__init__(menu)
        self._key = key
        self.action: QAction = menu.addAction(text)
        self.action.setVisible(False)
        self.action.triggered.connect(lambda _checked=False: act())
        menu.aboutToShow.connect(lambda: self.action.setVisible(False))
        menu.installEventFilter(self)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802 - Qt's name
        """Show the action on its key (the menu's own keys go on to the menu)."""
        del watched
        pressed = event.type() == QEvent.Type.KeyPress and isinstance(event, QKeyEvent)
        if not pressed or not isinstance(event, QKeyEvent) or event.key() != self._key:
            return False
        self.action.setVisible(True)
        return True
