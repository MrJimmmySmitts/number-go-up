"""Tests for folding the Town Square's panels on the desktop (the accordion), run offscreen."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

from checks import present

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication
    from qt_fakes import qt_app
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from sealbox.keys import ScryptCost

from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.square.fold import FOLDED_SETTING
from numbergoup.square.layout import DEFAULT

CHEAP = ScryptCost(n=2**10)
PASSWORD = "correct horse"


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class FoldTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.store = ProfileStore(Path(self._dir.name), cost=CHEAP)
        database, _ = self.store.create("Jim", PASSWORD)
        self.profile_id = self.store.profiles()[0].id
        self.window = self.open(Book(database))

    def open(self, book: Book):  # type: ignore[no-untyped-def]
        from numbergoup.ui_qt.app import MainWindow

        window = MainWindow(book)
        window.resize(1900, 1000)
        window.show()
        self.app.processEvents()
        self.addCleanup(lambda: window.close() if window.isVisible() else None)
        return window

    def grid(self):  # type: ignore[no-untyped-def]
        return present(self.window.panels).grid

    def slot(self, name: str):  # type: ignore[no-untyped-def]
        return self.grid().slots[name]

    def test_every_panel_has_a_fold_arrow_in_its_banner(self) -> None:
        for placement in DEFAULT:
            button = self.slot(placement.name).fold_button
            self.assertIsNotNone(button, placement.name)
            self.assertTrue(present(button).isVisible(), placement.name)
            self.assertLessEqual(
                present(button).width(), present(button).sizeHint().width(), "not stretched"
            )

    def test_folding_shrinks_a_panel_and_raises_the_ones_below(self) -> None:
        grid = self.grid()
        board, notes, journal = self.slot("board"), self.slot("notes"), self.slot("journal")
        open_board, open_notes = board.geometry(), notes.geometry()
        open_journal, open_height = journal.geometry(), grid.height()
        present(board.fold_button).click()
        self.app.processEvents()
        self.assertTrue(board.fold_bar.isVisible())
        self.assertFalse(board.panel.isVisible(), "folded to its bar")
        self.assertEqual(board.height(), board.folded_height())
        self.assertLess(board.height(), open_board.height() // 4)
        gave_back = open_board.height() - board.height()
        self.assertEqual(notes.geometry().top(), open_notes.top() - gave_back, "under it, risen")
        self.assertEqual(journal.geometry(), open_journal, "beside it, unmoved")
        self.assertEqual(grid.height(), open_height, "the Coffers still reach as far down")
        self.assertEqual(self.window.book.setting(FOLDED_SETTING, None), ["board"], "kept")

        again = self.reopened()
        board = again.panels.grid.slots["board"]
        self.assertTrue(board.folded, "still folded when the app opens again")
        self.click(board.fold_bar)  # a click on the bar opens it
        self.app.processEvents()
        self.assertFalse(board.folded)
        self.assertTrue(board.panel.isVisible())
        self.assertEqual(board.geometry(), again.panels.grid.area(DEFAULT.get("board")))
        self.assertEqual(again.book.setting(FOLDED_SETTING, None), [])

    def test_unlock_mode_opens_the_panels_and_locking_folds_them_again(self) -> None:
        grid = self.grid()
        grid.fold("journal")
        self.app.processEvents()
        self.window.set_unlocked(True)
        self.app.processEvents()
        journal = self.slot("journal")
        self.assertFalse(journal.fold_bar.isVisible(), "open while the panels are arranged")
        self.assertEqual(journal.geometry(), grid.area(DEFAULT.get("journal")))
        self.window.set_unlocked(False)
        self.app.processEvents()
        self.assertTrue(journal.fold_bar.isVisible())
        self.assertEqual(journal.height(), journal.folded_height())

    def test_stacked_panels_close_up_under_a_folded_one(self) -> None:
        from numbergoup.ui_qt.square.grid import SPACING, STACK_BELOW

        grid = self.grid()
        self.window.resize(1100, 1000)
        self.app.processEvents()
        grid.setFixedWidth(STACK_BELOW - 100)
        self.app.processEvents()
        self.assertTrue(grid.stacked)
        stats = self.slot("stats")
        grid.fold("stats")
        self.app.processEvents()
        self.assertEqual(stats.geometry().top(), 0)
        self.assertEqual(stats.height(), stats.folded_height())
        following = sorted(DEFAULT, key=lambda p: (p.row, p.column))[1]
        self.assertEqual(self.slot(following.name).geometry().top(), stats.height() + SPACING)

    def reopened(self):  # type: ignore[no-untyped-def]
        self.window.close()
        self.app.processEvents()
        return self.open(Book(self.store.unlock(self.profile_id, PASSWORD)))

    def click(self, widget) -> None:  # type: ignore[no-untyped-def]
        point = QPointF(widget.width() / 2, widget.height() / 2)
        for kind in (QMouseEvent.Type.MouseButtonPress, QMouseEvent.Type.MouseButtonRelease):
            event = QMouseEvent(
                kind,
                point,
                widget.mapToGlobal(point),
                Qt.MouseButton.LeftButton,
                Qt.MouseButton.LeftButton,
                Qt.KeyboardModifier.NoModifier,
            )
            QApplication.sendEvent(widget, event)
