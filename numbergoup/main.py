"""Start-up: check the needed packages are installed, then open the Qt UI.

``--tk`` opens the older Tkinter UI instead, while it's still kept as a fallback.
"""

from __future__ import annotations

import contextlib
import ctypes
import importlib.util
import sqlite3
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import TYPE_CHECKING

from numbergoup.domain.constants import APP_NAME
from numbergoup.domain.errors import UserError
from numbergoup.profiles import find_unencrypted_data
from numbergoup.service.book import Book
from numbergoup.storage.database import Database
from numbergoup.storage.files import default_data_dir

if TYPE_CHECKING:
    import tkinter as tk

TK_FLAG = "--tk"

# The import name each UI needs, and the pip package that provides it.
QT_PACKAGES = {"cryptography": "cryptography", "PySide6": "PySide6-Essentials"}
TK_PACKAGES = {"cryptography": "cryptography"}


def missing_packages(needed: dict[str, str]) -> list[str]:
    """Return the pip names of the packages in ``needed`` that aren't installed."""
    return [pip for name, pip in needed.items() if importlib.util.find_spec(name) is None]


def missing_message(packages: Sequence[str]) -> str:
    """Return what to tell someone missing ``packages``."""
    names = " and ".join(f"'{name}'" for name in packages)
    return (
        f"{APP_NAME} needs {names} to run.\n\n"
        "Install by running this in a terminal, then start the app again:\n\n"
        f"    python -m pip install {' '.join(packages)}"
    )


def show_plain_error(text: str) -> None:
    """Report a start-up problem without any UI toolkit (one may be what's missing)."""
    if sys.platform == "win32":
        with contextlib.suppress(AttributeError, OSError):
            ctypes.windll.user32.MessageBoxW(None, text, APP_NAME, 0x10)  # MB_ICONERROR
            return
    print(text, file=sys.stderr)


def enable_sharp_text() -> None:
    """Ask Windows not to blur Tk windows on high-resolution screens (Qt does this itself)."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        with contextlib.suppress(AttributeError, OSError):
            ctypes.windll.user32.SetProcessDPIAware()


def run_qt(folder: Path) -> int:
    """Open the Qt UI on the profiles in ``folder``; return the exit code."""
    missing = missing_packages(QT_PACKAGES)
    if missing:
        show_plain_error(missing_message(missing))
        return 1
    # Imported here so missing packages are reported rather than crash.
    from numbergoup.ui_qt.main import run  # noqa: PLC0415

    return run(folder)


# ----- the Tkinter UI (kept as a fallback for now) -----


def start(root: tk.Tk, folder: Path, legacy: Iterable[Path] | None = None) -> None:
    """Show the Tk profile picker in ``root``, then the app once a profile is unlocked.

    ``legacy`` is where to look for Daybook data (see :func:`numbergoup.profiles.find_unencrypted_data`).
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


def run_tk(folder: Path) -> int:
    """Open the Tk UI on the profiles in ``folder``; return the exit code."""
    import tkinter as tk  # noqa: PLC0415
    from tkinter import messagebox  # noqa: PLC0415

    missing = missing_packages(TK_PACKAGES)
    if missing:
        show_plain_error(missing_message(missing))
        return 1
    enable_sharp_text()
    root = tk.Tk()
    try:
        start(root, folder)
    except (UserError, OSError, sqlite3.Error) as error:
        root.withdraw()
        messagebox.showerror(APP_NAME, f"{APP_NAME} couldn't open its data.\n\n{error}")
        root.destroy()
        return 1
    root.mainloop()
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Open Number Go Up (the Qt UI, or the Tk UI with ``--tk``); return the exit code."""
    args = sys.argv[1:] if argv is None else argv
    try:
        folder = default_data_dir()
    except OSError as error:
        show_plain_error(f"{APP_NAME} couldn't open its data folder.\n\n{error}")
        return 1
    return run_tk(folder) if TK_FLAG in args else run_qt(folder)
