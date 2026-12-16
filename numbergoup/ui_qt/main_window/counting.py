"""Counting what's done in the app on the desktop: clicks, keys, minutes, pages and windows.

:class:`UsageCounter` watches the whole application's events (only that a mouse button
or a key went down, never which, or where) and gives them to the profile's
:class:`~numbergoup.service.usage.UsageService`. Every minute the window is in front
counts a minute, and the counts are saved; the book saves the rest as it closes. A count
that reaches a milestone is celebrated at the top of the window, and so is a secret found:
looked for a moment after each change to the profile, and each minute.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QEvent, QObject, QPoint, Qt, QTimer
from PySide6.QtGui import QKeyEvent, QWindow
from PySide6.QtWidgets import QApplication, QWidget

from numbergoup.domain.progress import Outcome
from numbergoup.domain.usage import CLICKS, KEYS, MINUTES, OPENS, VISITS
from numbergoup.service.usage import UsageService

MINUTE_MS = 60_000
LOOK_AFTER_MS = 1_200
"""How long after a change secrets are looked for: after its own celebration has begun."""
_POPUPS = (Qt.WindowType.Popup, Qt.WindowType.ToolTip)  # menus and tips aren't windows opened


def _repeated(event: QEvent) -> bool:
    """Return whether a key press is the key held down (repeating), not pressed again."""
    return isinstance(event, QKeyEvent) and event.isAutoRepeat()


def _opened(watched: QObject, main: QWidget) -> bool:
    """Return whether a shown widget is a window opened (not ``main``, a menu or a tip)."""
    return (
        isinstance(watched, QWidget)
        and watched.isWindow()
        and watched is not main
        and watched.windowType() not in _POPUPS
    )


class UsageCounter(QObject):
    """Counts what's done in ``window``'s application while its profile is open."""

    def __init__(
        self,
        window: QWidget,
        usage: UsageService,
        celebrate: Callable[[QWidget, QPoint, Outcome], None],
        discover: Callable[[], Outcome | None] = lambda: None,
    ) -> None:
        """Count into ``usage``; ``celebrate`` shows a milestone (on a page, at a point).

        ``discover`` looks for secrets newly found (:meth:`changed`, and each minute).
        """
        super().__init__(window)
        self._window = window
        self._usage = usage
        self._celebrate = celebrate
        self._discover = discover
        self._timer = QTimer(self)
        self._timer.setInterval(MINUTE_MS)
        self._timer.timeout.connect(self._minute)
        self._look = QTimer(self)  # after a change has had its own celebration
        self._look.setSingleShot(True)
        self._look.setInterval(LOOK_AFTER_MS)
        self._look.timeout.connect(self._find_secrets)

    def changed(self) -> None:
        """Look for secrets a moment after the profile changes (once for a burst of changes)."""
        self._look.start()

    def _find_secrets(self) -> None:
        found = self._discover()
        if found is not None:
            self._show(found)

    def start(self) -> None:
        """Count this opening, and start counting the rest."""
        self.count(OPENS)
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)
        self._timer.start()

    def stop(self) -> None:
        """Stop counting and save what's counted (before the database closes)."""
        self._timer.stop()
        self._look.stop()
        app = QApplication.instance()
        if app is not None:
            app.removeEventFilter(self)
        self._usage.save()

    def count(self, counter: str) -> None:
        """Count one more of ``counter``, and celebrate it if it reached a milestone."""
        outcome = self._usage.count(counter)
        if outcome is not None:  # after the event that counted, not in its middle
            QTimer.singleShot(0, self, lambda: self._show(outcome))

    def _show(self, outcome: Outcome) -> None:
        page = self._window.window()
        if page.isVisible():
            self._celebrate(page, QPoint(page.width() // 2, page.height() // 8), outcome)

    def _minute(self) -> None:
        if self._window.isActiveWindow() or QApplication.activeWindow() is not None:
            self.count(MINUTES)
        self._usage.save()
        self._find_secrets()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802 - Qt's name
        """Count a mouse button or key going down, and a window opening; let them all through."""
        kind = event.type()
        if isinstance(watched, QWindow):  # each press reaches its window once, then its widgets
            if kind == QEvent.Type.MouseButtonPress:
                self.count(CLICKS)
            elif kind == QEvent.Type.KeyPress and not _repeated(event):
                self.count(KEYS)
        elif kind == QEvent.Type.Show and _opened(watched, self._window):
            self.count(VISITS)
        return False
