"""Tests for Arcane Supplies' page in the app: opening the shop, selling, the week's end."""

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

from arcadekit.core import Phase
from arcanesupplies.classic.layout import Box
from arcanesupplies.classic.store import Store
from arcanesupplies.drawing.said import said
from arcanesupplies.week.customers import Customer
from arcanesupplies.week.day import DAY
from arcanesupplies.week.game import DAYS, Week
from arcanesupplies.week.shop import START_COIN
from arcanesupplies.week.wares import Faction, Ware
from checks import present
from sealbox.keys import ScryptCost

from numbergoup.games.cabinets import Cabinet
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book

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

    def game(self) -> Week:
        game = self.view.game
        assert isinstance(game, Week)
        return game

    def click(self, box: Box) -> None:
        point = self.view.fit().to_screen(box.left + box.width / 2, box.top + box.height / 2)
        QTest.mouseClick(
            self.view, Qt.MouseButton.LeftButton, pos=QPoint(round(point[0]), round(point[1]))
        )

    def status(self) -> str:
        return present(self.window._status).text()

    def test_it_opens_on_the_week_waiting_for_the_shop_to_open(self) -> None:
        self.assertIn("open the shop", self.view.note())
        self.assertIn("Haggle asks for more", self.page.controls.text())
        self.assertEqual(self.page.bar.score_caption.text(), "MADE")
        self.assertEqual(self.game().level, 1, "the character's level")
        self.view.setFocus()
        QTest.keyClick(self.view, Qt.Key.Key_Return)
        self.assertIs(self.game().phase, Phase.PLAYING)
        self.assertEqual(self.view.note(), "")

    def test_clicks_haggle_and_sell(self) -> None:
        game = self.game()
        layout = game.layout
        self.click(layout.shelves[0])  # (opens the shop)
        game.day.next_at = 10**9
        game.day.queue = [Customer(Faction.GUILD, Ware.CRYSTAL, 10, 16, 30.0, 30.0)]
        self.click(layout.haggle)
        self.assertEqual(game.day.queue[0].offer, 13)
        self.click(layout.shelves[game.shop.shelves.index(Ware.CRYSTAL)])
        self.assertEqual(game.shop.coin, START_COIN + 13)
        self.assertEqual(said(game.day.note, game.day.note_ware, game.day.note_coin),
                         "Sold the mana crystal for 13c")  # fmt: skip
        self.view.tick(0.1)
        self.assertFalse(self.view.grab().isNull())

    def test_the_weeks_end_is_noted_with_what_was_made(self) -> None:
        game = self.game()
        self.click(game.layout.shelves[0])
        game.number = DAYS
        game.shop.coin = START_COIN + 37
        game.day.seconds = DAY - 0.05
        for _ in range(4):
            self.view.tick(0.05)
        self.assertTrue(game.over)
        self.assertEqual(self.view.note(), "", "the field shows its own summary")
        self.assertIn("New best: 37", self.status())
        self.window.close_game()
        cards = present(self.window.panels).side_quests.cards
        card = next(card for card in cards if card.cabinet is Cabinet.STORE)
        self.assertIn("37", card.note.text())

    def test_the_old_shop_is_the_classic(self) -> None:
        self.page.pick("classic")
        self.assertIsInstance(self.view.game, Store)


if __name__ == "__main__":
    unittest.main()
