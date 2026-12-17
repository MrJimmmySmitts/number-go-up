"""Tests for folding Mini view's Tasks page: the character and the Bounty Board, run offscreen."""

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
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QProgressBar
    from qt_fakes import qt_app
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from checks import add_default_tasks, present
from sealbox.keys import ScryptCost

from numbergoup.pocket.square import BOARD, CHARACTER
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book

CHEAP = ScryptCost(n=2**10)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class MiniFoldTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def setUp(self) -> None:
        from numbergoup.ui_qt.app import MainWindow

        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.store = ProfileStore(Path(self._dir.name), cost=CHEAP)
        database, _ = self.store.create("Jim", "correct horse")
        self.book = Book(database)
        add_default_tasks(self.book)
        self.window = MainWindow(self.book)
        self.window.show()
        self.addCleanup(self.window.close)
        self.settle()
        self.window.open_mini()
        self.settle()
        self.tasks = present(self.window.mini).tasks

    def settle(self, seconds: float = 0.05) -> None:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.app.processEvents()
            time.sleep(0.005)

    def heading(self):  # type: ignore[no-untyped-def]
        from numbergoup.ui_qt.windows.mini_parts import FoldHeading

        return present(self.tasks.widget()).findChild(FoldHeading)

    def bars(self) -> int:
        return len(present(self.tasks.widget()).findChildren(QProgressBar))

    def test_a_click_on_the_board_banner_folds_it_and_it_stays_folded(self) -> None:
        self.assertTrue(self.tasks.rows(), "tasks to hold at first")
        QTest.keyClicks(self.tasks.quick_add, "Half typed")
        QTest.mouseClick(self.heading(), Qt.MouseButton.LeftButton, pos=QPoint(20, 10))
        self.settle()
        self.assertEqual(self.tasks.rows(), [], "no tasks while the board is folded")
        self.assertTrue(self.heading().folded)
        self.assertTrue(self.tasks.quick_add.isHidden())
        self.assertEqual(self.book.setting("mini.folded", None), [BOARD], "kept")
        self.tasks.refresh()  # (as when the page is drawn again)
        self.assertEqual(self.tasks.rows(), [], "still folded")
        self.heading().arrow.click()  # the arrow opens it too
        self.settle()
        self.assertTrue(self.tasks.rows())
        self.assertFalse(self.tasks.quick_add.isHidden())
        self.assertEqual(self.tasks.quick_add.text(), "Half typed", "what was typed stays")

    def test_the_character_folds_to_its_level_line(self) -> None:
        self.assertEqual(self.bars(), 1, "the XP bar shows")
        self.tasks.fold(CHARACTER)
        self.settle()
        self.assertEqual(self.bars(), 0, "folded to the level line")
        self.assertTrue(self.tasks.rows(), "the board stays open")
        self.tasks.fold(CHARACTER)
        self.assertEqual(self.bars(), 1)

    def test_damaged_folds_read_as_nothing_folded(self) -> None:
        for damaged in ("board", {"board": 1}, ["journal"], ["'; DROP TABLE settings; --"]):
            self.book.set_setting("mini.folded", damaged)
            self.assertEqual(self.tasks.folded(), frozenset(), repr(damaged))
