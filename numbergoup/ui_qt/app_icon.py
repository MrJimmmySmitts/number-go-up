"""The app's own icon for its windows and the taskbar (drawn by ``tools/make_icons.py``)."""

from __future__ import annotations

import contextlib
import ctypes
import sys
from importlib import resources

from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QApplication

ICON_FILE = "icon.png"  # in numbergoup/data
APP_ID = "AlloWorld.NumberGoUp"  # how Windows groups the app's windows on the taskbar


def app_icon() -> QIcon:
    """Return the app's icon (an empty one if its file is missing)."""
    pixmap = QPixmap()
    with contextlib.suppress(OSError):
        pixmap.loadFromData(resources.files("numbergoup").joinpath("data", ICON_FILE).read_bytes())
    return QIcon(pixmap)


def use_app_icon() -> None:
    """Give every window the app's icon, and on Windows the taskbar too.

    Run as ``pythonw``, Windows would otherwise group the windows under Python's icon.
    """
    QApplication.setWindowIcon(app_icon())
    if sys.platform == "win32":
        with contextlib.suppress(AttributeError, OSError):
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
