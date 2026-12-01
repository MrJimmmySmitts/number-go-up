"""Start-up: pick and unlock a profile, then show the window."""

from __future__ import annotations

import contextlib
import ctypes
import importlib.util
import sqlite3
import sys
import tkinter as tk
from collections.abc import Iterable
from pathlib import Path
from tkinter import messagebox

from numbergoup.domain.constants import APP_NAME, DATABASE_NAME, LEGACY_JSON_NAME
from numbergoup.domain.errors import UserError
from numbergoup.service.book import Book
from numbergoup.storage.database import Database
from numbergoup.storage.files import default_data_dir
from numbergoup.storage.legacy import adopt_legacy_database, legacy_database_paths

MISSING_CRYPTOGRAPHY = (
    f"{APP_NAME} needs the 'cryptography' package to encrypt your data.\n\n"
    "Install it by running this in a terminal, then start the app again:\n\n"
    "    python -m pip install cryptography"
)


def enable_sharp_text() -> None:
    """Ask Windows not to blur the window on high-resolution screens."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        with contextlib.suppress(AttributeError, OSError):
            ctypes.windll.user32.SetProcessDPIAware()


def find_unencrypted_data(folder: Path, legacy: Iterable[Path] | None = None) -> Path | None:
    """Return the pre-profiles database to import, gathering older Daybook data first.

    Daybook's database (looked for in ``legacy``, by default where Daybook kept
    it) is copied, never moved, into ``folder``, and Daybook's JSON file is
    read into it, as earlier versions did on first run.
    """
    path = folder / DATABASE_NAME
    with contextlib.suppress(OSError, sqlite3.Error):
        adopt_legacy_database(path, legacy_database_paths() if legacy is None else legacy)
    if not path.exists() and (folder / LEGACY_JSON_NAME).is_file():
        Database(path).close()  # creating it imports the JSON
    return path if path.is_file() else None


def start(root: tk.Tk, folder: Path, legacy: Iterable[Path] | None = None) -> None:
    """Show the profile picker in ``root``, then the app once a profile is unlocked.

    ``legacy`` is where to look for Daybook data (see :func:`find_unencrypted_data`).
    """
    # Imported here so a missing 'cryptography' can be reported rather than crash.
    from numbergoup.profiles import ProfileStore  # noqa: PLC0415
    from numbergoup.ui.app import App  # noqa: PLC0415
    from numbergoup.ui.login import LoginScreen  # noqa: PLC0415

    store = ProfileStore(folder)
    import_from = None if store.profiles() else find_unencrypted_data(folder, legacy)

    def open_app(database: Database) -> None:
        App(root, Book(database))

    LoginScreen(root, store, open_app, import_from=import_from)


def main() -> None:
    """Open Number Go Up."""
    enable_sharp_text()
    root = tk.Tk()
    if importlib.util.find_spec("cryptography") is None:
        root.withdraw()
        messagebox.showerror(APP_NAME, MISSING_CRYPTOGRAPHY)
        root.destroy()
        return
    try:
        start(root, default_data_dir())
    except (UserError, OSError, sqlite3.Error) as error:
        root.withdraw()
        messagebox.showerror(APP_NAME, f"{APP_NAME} couldn't open its data.\n\n{error}")
        root.destroy()
        return
    root.mainloop()
