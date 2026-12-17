"""Tests for the choice switch: a wrapping one keeps every label whole, run offscreen."""

from __future__ import annotations

import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtWidgets import QApplication, QPushButton
    from qt_fakes import qt_app
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from checks import add_default_tasks, present
from sealbox.keys import ScryptCost

from numbergoup.pocket.board import DAILY
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book

CHEAP = ScryptCost(n=2**10)


def rows_of(buttons: list[QPushButton]) -> int:
    """Return how many rows ``buttons`` are laid out in."""
    return len({button.y() for button in buttons})


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class WrappingSwitchTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def settle(self) -> None:
        end = time.monotonic() + 0.05
        while time.monotonic() < end:
            self.app.processEvents()

    def switch_at(self, width: int) -> list[QPushButton]:
        from numbergoup.ui_qt.widgets.view_switch import ViewSwitch

        switch = ViewSwitch(DAILY, wrap=True)
        self.addCleanup(switch.deleteLater)
        switch.resize(width, switch.height())
        switch.show()
        self.settle()
        return list(switch.buttons.values())

    def assert_whole(self, buttons: list[QPushButton]) -> None:
        for button in buttons:
            self.assertGreaterEqual(button.width(), button.sizeHint().width(), button.text())

    def test_a_wide_switch_is_one_row(self) -> None:
        buttons = self.switch_at(3000)
        self.assertEqual(rows_of(buttons), 1)
        self.assert_whole(buttons)

    def test_a_narrow_switch_wraps_and_keeps_every_label_whole(self) -> None:
        widest = max(button.sizeHint().width() for button in self.switch_at(3000))
        buttons = self.switch_at(widest * 3)
        self.assertGreater(rows_of(buttons), 1)
        self.assert_whole(buttons)

    def test_its_rows_fill_the_width(self) -> None:
        widest = max(button.sizeHint().width() for button in self.switch_at(3000))
        width = widest * 3
        buttons = self.switch_at(width)
        for top in {button.y() for button in buttons}:
            row = [button for button in buttons if button.y() == top]
            right = max(button.x() + button.width() for button in row)
            self.assertEqual(right, width)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class MiniSwitchTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def test_mini_views_list_switch_shows_every_label_whole_at_its_narrowest(self) -> None:
        from numbergoup.ui_qt.app import MainWindow
        from numbergoup.ui_qt.widgets.view_switch import ViewSwitch
        from numbergoup.ui_qt.windows.mini import MIN_WIDTH

        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        database, _ = ProfileStore(Path(folder.name), cost=CHEAP).create("Jim", "correct horse")
        book = Book(database)
        add_default_tasks(book)
        window = MainWindow(book)
        window.show()
        self.addCleanup(window.close)
        window.open_mini()
        mini = present(window.mini)
        mini.resize(MIN_WIDTH, 720)
        end = time.monotonic() + 0.1
        while time.monotonic() < end:
            self.app.processEvents()
        switch = mini.findChildren(ViewSwitch)[0]
        for button in switch.buttons.values():
            self.assertGreaterEqual(button.width(), button.sizeHint().width(), button.text())


if __name__ == "__main__":
    unittest.main()
