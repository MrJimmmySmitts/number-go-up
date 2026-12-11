"""The status line along the bottom, and running data operations that report problems there."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from typing import Any, TypeVar

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QLabel

from numbergoup.domain.errors import UserError
from numbergoup.ui_qt.style import set_kind

T = TypeVar("T")


class StatusLine(QLabel):
    """A one-line message that clears itself after a few seconds."""

    def __init__(self) -> None:
        """Start empty."""
        super().__init__("")
        self.setObjectName("status")
        self._timer = QTimer(self)  # owned by the line: stops when it's deleted
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(lambda: self.show_message(""))

    def show_message(self, message: str, *, error: bool = False, seconds: int = 6) -> None:
        """Show ``message`` (styled as an error, if it is one) for ``seconds``."""
        self.setText(message)
        set_kind(self, error=error)
        if message:
            self._timer.start(seconds * 1000)


def run_reporting(
    say: Callable[..., None],
    operation: Callable[..., T],
    *args: Any,
    refused: Callable[[], None] | None = None,
) -> T | None:
    """Run a data operation, reporting problems through ``say`` (with ``refused``'s sound).

    ``refused`` plays when the operation is turned down; the system's beep if not given.

    Returns the operation's result, or ``None`` if it failed. Operations that
    return nothing give back ``True`` on success.
    """
    try:
        result = operation(*args)
    except UserError as error:
        say(str(error), error=True)
        (refused or QApplication.beep)()
        return None
    except (OSError, sqlite3.Error) as error:
        say(f"Couldn't save that: {error}", error=True)
        (refused or QApplication.beep)()
        return None
    return True if result is None else result  # type: ignore[return-value]
