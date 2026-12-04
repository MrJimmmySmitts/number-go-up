"""The Qt part of ``--smoke-test``: open the main window off screen, then close it."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from numbergoup.service.book import Book
from numbergoup.ui_qt.app import MainWindow
from numbergoup.ui_qt.app_icon import app_icon


def open_and_close(book: Book) -> str:
    """Show the main window on ``book`` and close it (which closes the book).

    Returns the name of the Qt display plugin used. Raises if the app's icon is
    missing (a bundle without its data files).
    """
    app = QApplication.instance() or QApplication(sys.argv[:1])
    if app_icon().isNull():
        raise RuntimeError("the app's icon is missing")
    window = MainWindow(book)
    window.show()
    app.processEvents()
    window.close()
    app.processEvents()
    return QApplication.platformName()
