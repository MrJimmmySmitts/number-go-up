"""A slot for one of the main window's own windows (Records, Mini view, Link a phone)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Generic, TypeVar

from PySide6.QtWidgets import QWidget

W = TypeVar("W", bound=QWidget)


class WindowSlot(Generic[W]):
    """Holds at most one window: made when first wanted, forgotten once it closes."""

    def __init__(self, make: Callable[[], W]) -> None:
        """``make`` builds the window when it's first wanted."""
        self._make = make
        self.window: W | None = None
        """The window, while there is one."""

    def get(self) -> W:
        """Return the window, making it if there isn't one."""
        if self.window is None:
            self.window = self._make()
        return self.window

    def open(self) -> W:
        """Show the window (making it if need be) in front, and return it."""
        window = self.get()
        window.show()
        window.raise_()
        window.activateWindow()
        return window

    def take(self) -> W | None:
        """Forget the window and return it (the caller tidies it away)."""
        window, self.window = self.window, None
        return window

    def forget(self) -> None:
        """Forget the window once it has closed, deleting it."""
        window = self.take()
        if window is not None:
            window.deleteLater()

    def discard(self) -> None:
        """Hide and delete the window (the main window is closing)."""
        window = self.take()
        if window is not None:
            window.hide()
            window.deleteLater()
