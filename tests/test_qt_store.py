"""Tests for the Storefront's page: opening the shop, selling, haggling and closing."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from qt_fakes import qt_app
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from checks import present

from numbergoup.drawing.store import note_text
from numbergoup.games.arcade.core import STEPS_A_SECOND, Phase
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.store import (
    DAY,
    GOODS,
    START_COIN,
    Customer,
    Good,
    Store,
)
from numbergoup.games.store_layout import WIDE, Box
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.vault import ScryptCost

CHEAP = ScryptCost(n=2**10)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class StorePageTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def setUp(self) -> None:
        from numbergoup.ui_qt.app import MainWindow

        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        store = ProfileStore(Path(self._dir.name), cost=CHEAP)
        database, _ = store.create("Jim", "correct horse")
        self.book = Book(database)
        self.window = MainWindow(self.book)
        self.window.resize(1600, 1000)
        self.window.show()
        self.addCleanup(lambda: self.window.close() if self.window.isVisible() else None)
        self.app.processEvents()
        self.window.open_game(Cabinet.STORE)
        self.app.processEvents()
        self.page = present(self.window.pages).game
        self.view = self.page.view

    def game(self) -> Store:
        game = self.view.game
        assert isinstance(game, Store)
        return game

    def click(self, box: Box) -> None:
        point = self.view.fit().to_screen(box.left + box.width / 2, box.top + box.height / 2)
        QTest.mouseClick(
            self.view, Qt.MouseButton.LeftButton, pos=QPoint(round(point.x()), round(point.y()))
        )

    def status(self) -> str:
        return present(self.window._status).text()

    def test_it_opens_waiting_for_the_shop_to_open(self) -> None:
        self.assertIn("open the shop", self.view.note())
        self.assertIn("Haggle asks for more", self.page.controls.text())
        self.assertEqual(self.page.bar.score_caption.text(), "MADE")
        self.view.setFocus()
        QTest.keyClick(self.view, Qt.Key.Key_Return)
        self.assertIs(self.game().phase, Phase.PLAYING)
        self.assertEqual(self.view.note(), "")

    def test_clicks_haggle_and_sell(self) -> None:
        self.click(WIDE.shelves[0])  # (opens the shop)
        game = self.game()
        game.queue.insert(0, Customer(Good.CHEESE, 4, 7, 30.0, 30.0))
        self.click(WIDE.haggle)
        self.assertEqual(game.queue[0].offer, 5)
        self.assertEqual(note_text(game), "They'll pay 5c")
        self.click(WIDE.shelves[GOODS.index(Good.CHEESE)])
        self.assertEqual(game.coin, START_COIN + 5)
        self.assertEqual(note_text(game), "Sold the cheese for 5c")
        self.view.tick(0.1)
        self.assertFalse(self.view.grab().isNull())

    def test_closing_time_ends_the_day_with_what_was_made(self) -> None:
        self.click(WIDE.shelves[0])
        game = self.game()
        game.coin = START_COIN + 37
        game.score = 37
        game.queue.clear()
        game.ticks = round((DAY - 0.1) * STEPS_A_SECOND)
        for _ in range(4):
            self.view.tick(0.05)
        self.assertTrue(game.over)
        self.assertTrue(game.closed)
        self.assertEqual(self.view.note(), "", "the field shows its own summary")
        self.assertIn("New best: 37", self.status())
        self.window.close_game()
        cards = present(self.window.pages).taproom.cards
        card = next(card for card in cards if card.cabinet is Cabinet.STORE)
        self.assertEqual(card.note.text(), "Best 37  ·  1 played")


if __name__ == "__main__":
    unittest.main()
