"""Start-up: open the database and show the window."""

from __future__ import annotations

import contextlib
import ctypes
import sqlite3
import sys
import tkinter as tk
from tkinter import messagebox
from typing import TYPE_CHECKING

from numbergoup.domain import APP_NAME, DATABASE_NAME, UserError
from numbergoup.service import Book
from numbergoup.storage import (
    Database,
    adopt_legacy_database,
    default_data_dir,
    legacy_database_paths,
)

if TYPE_CHECKING:
    from numbergoup.ui.app import App


def enable_sharp_text() -> None:
    """Ask Windows not to blur the window on high-resolution screens."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        with contextlib.suppress(AttributeError, OSError):
            ctypes.windll.user32.SetProcessDPIAware()


def open_book() -> Book:
    """Open the database, first copying it over from the old Daybook folder if needed."""
    path = default_data_dir() / DATABASE_NAME
    adopted = None
    with contextlib.suppress(OSError, sqlite3.Error):
        adopted = adopt_legacy_database(path, legacy_database_paths())
    database = Database(path)
    if adopted is not None:
        database.notice = (
            f"Welcome to {APP_NAME}! Your Daybook data was copied across "
            f"(the original is still in {adopted.parent})."
        )
    return Book(database)


def main() -> None:
    """Open Number Go Up."""
    enable_sharp_text()
    try:
        book = open_book()
    except (UserError, OSError, sqlite3.Error) as error:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(APP_NAME, f"{APP_NAME} couldn't open its database.\n\n{error}")
        return
    root = tk.Tk()
    App(root, book)
    root.mainloop()
