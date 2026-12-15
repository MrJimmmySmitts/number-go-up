"""Start-up for the Qt UI: the login window, then the main window for the unlocked profile.

A profile remembered on this computer (:mod:`numbergoup.remember`) opens straight
away; if it can't, the login shows why. Lock profile closes the main window,
forgets Remember me and shows the login again.
"""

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
from numbergoup.remember import RememberedError, RememberMe, remember_me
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
        remember: RememberMe | None = None,
    ) -> None:
        """Open the profile remembered here, else show the login window for ``store``'s profiles.

        ``legacy`` is where to look for old Daybook data the first profile can bring in
        (default: where Daybook kept it; pass ``[]`` to skip). Nothing is copied unless
        the person asks. ``remember`` is Remember me (default: this computer's own).
        """
        self.store = store
        self.remember = remember or remember_me(store)
        import_from = None if store.profiles() else find_old_data(store.folder, legacy)
        self.login = LoginWindow(
            store, import_from=import_from, palette=palette, remember=self.remember
        )
        self.login.opened.connect(self._open)
        self.window: MainWindow | None = None
        if not self._open_remembered():
            self.login.show()

    def _open_remembered(self) -> bool:
        """Open the profile remembered here; on a problem, show its unlock page with why."""
        try:
            database = self.remember.open()
        except RememberedError as error:
            self.login.show_unlock(error.profile, str(error), error=True)
            return False
        if database is None:
            return False
        self._open(database)
        return True

    def _open(self, database: Database) -> None:
        self.window = MainWindow(Book(database), functools.partial(self._link, database))
        self.window.lock_requested.connect(functools.partial(self.lock, database.profile_id))
        self.window.showMaximized()
        self.login.hide()

    def lock(self, profile_id: str | None) -> None:
        """Close the open profile, forget Remember me here, and show its unlock page."""
        window, self.window = self.window, None
        remembered = self.remember.profile() is not None
        self.remember.forget()
        message = "Locked. Remember me is off on this computer." if remembered else "Locked."
        try:
            self.login.show_unlock(self.store.profile(profile_id or ""), message)
        except UserError:
            self.login.show_picker(message)
        self.login.show()  # first, so closing the window doesn't end the app
        if window is not None:
            window.close()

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
