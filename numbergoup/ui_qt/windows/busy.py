"""Running slow work (key stretching takes a moment) behind a busy message and cursor."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication

from numbergoup.domain.errors import UserError

PAINT_FIRST_MS = 20


class BusyRunner:
    """Runs one piece of work at a time, reporting how it went through ``say``."""

    def __init__(self, say: Callable[..., None]) -> None:
        """``say(text, error=...)`` shows the busy message and any problem."""
        self._say = say
        self.busy = False
        """Whether work is under way."""

    def run(self, work: Callable[[], None], busy: str) -> None:
        """Run ``work`` once the ``busy`` message has painted (unless work is under way)."""
        if self.busy:
            return
        self.busy = True
        self._say(busy)
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)

        def go() -> None:
            try:
                work()
            except UserError as error:
                self._say(str(error), error=True)
            except OSError as error:
                self._say(f"Something went wrong saving your data: {error}", error=True)
            finally:
                self.busy = False
                QApplication.restoreOverrideCursor()

        QTimer.singleShot(PAINT_FIRST_MS, go)  # let the busy message paint first
