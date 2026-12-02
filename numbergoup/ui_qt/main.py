"""Start-up for the Qt UI: the login window, then the main window for the unlocked profile."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from PySide6.QtWidgets import QApplication

from numbergoup.palette import LIGHT, Palette
from numbergoup.profiles import ProfileStore, find_unencrypted_data
from numbergoup.service.book import Book
from numbergoup.storage.database import Database
from numbergoup.ui_qt.app import MainWindow
from numbergoup.ui_qt.login import LoginWindow


class QtSession:
    """Holds the open windows: login first, then the main window once unlocked."""

    def __init__(
        self,
        store: ProfileStore,
        *,
        legacy: Iterable[Path] | None = None,
        palette: Palette = LIGHT,
    ) -> None:
        """Show the login window for ``store``'s profiles.

        ``legacy`` is where to look for old Daybook data to import (default: where
        Daybook kept it; pass ``[]`` to skip).
        """
        self.store = store
        import_from = None if store.profiles() else find_unencrypted_data(store.folder, legacy)
        self.login = LoginWindow(store, import_from=import_from, palette=palette)
        self.login.opened.connect(self._open)
        self.window: MainWindow | None = None
        self.login.show()

    def _open(self, database: Database) -> None:
        self.window = MainWindow(Book(database))
        self.window.show()
        self.login.hide()


def run(folder: Path, *, legacy: Iterable[Path] | None = None) -> int:
    """Run the Qt UI on the profiles in ``folder`` until the windows close."""
    app = QApplication.instance() or QApplication([])
    session = QtSession(ProfileStore(folder), legacy=legacy)
    exit_code = app.exec()
    del session
    return int(exit_code)
