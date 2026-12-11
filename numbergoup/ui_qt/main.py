"""Start-up for the Qt UI: the login window, then the main window for the unlocked profile."""

from __future__ import annotations

import functools
import sqlite3
import sys
from collections.abc import Iterable
from pathlib import Path

from PySide6.QtWidgets import QApplication, QMessageBox
from sketchkit.palette import Palette

from numbergoup.domain.constants import APP_NAME
from numbergoup.domain.errors import UserError
from numbergoup.palette import DEFAULT_THEME
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.storage.database import Database
from numbergoup.storage.old_data import find_old_data
from numbergoup.ui_qt.app import MainWindow
from numbergoup.ui_qt.app_icon import use_app_icon
from numbergoup.ui_qt.phone_link import PhoneLink
from numbergoup.ui_qt.transitions import WindowFades
from numbergoup.ui_qt.widgets.tip import ThemedTips
from numbergoup.ui_qt.windows.login import LoginWindow


class QtSession:
    """Holds the open windows: login first, then the main window once unlocked."""

    def __init__(
        self,
        store: ProfileStore,
        *,
        legacy: Iterable[Path] | None = None,
        palette: Palette = DEFAULT_THEME,
    ) -> None:
        """Show the login window for ``store``'s profiles.

        ``legacy`` is where to look for old Daybook data the first profile can bring in
        (default: where Daybook kept it; pass ``[]`` to skip). Nothing is copied unless
        the person asks.
        """
        self.store = store
        import_from = None if store.profiles() else find_old_data(store.folder, legacy)
        self.login = LoginWindow(store, import_from=import_from, palette=palette)
        self.login.opened.connect(self._open)
        self.window: MainWindow | None = None
        self.login.show()

    def _open(self, database: Database) -> None:
        self.window = MainWindow(Book(database), functools.partial(self._link, database))
        self.window.showMaximized()
        self.login.hide()

    def _link(self, database: Database, window: MainWindow) -> PhoneLink | None:
        """Make the link to phones for an open, encrypted profile."""
        profile_id = database.profile_id
        if profile_id is None or not database.encrypted:
            return None
        return PhoneLink(
            window.book,
            profile_id,
            lambda: self.store.link_bundle(profile_id, database),
            prepare=window.save_pending,
            parent=window,
        )


def run(folder: Path, *, legacy: Iterable[Path] | None = None) -> int:
    """Run the Qt UI on the profiles in ``folder`` until the windows close."""
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    use_app_icon()
    fades = WindowFades(app)  # every window and dialog fades in as it opens
    app.installEventFilter(fades)
    tips = ThemedTips(app)  # every tooltip in the theme, never a widget's own colours
    app.installEventFilter(tips)
    try:
        session = QtSession(ProfileStore(folder), legacy=legacy)
    except (UserError, OSError, sqlite3.Error) as error:
        QMessageBox.critical(None, APP_NAME, f"{APP_NAME} couldn't open its data.\n\n{error}")
        return 1
    exit_code = app.exec()
    del session
    return int(exit_code)
