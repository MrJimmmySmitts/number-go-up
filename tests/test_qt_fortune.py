"""Tests for The Fortune Teller's page in the app: clicks, a drag, the card back, a win."""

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
from fortuneteller.embed import Reading
from fortuneteller.places import Kind, Place
from sealbox.keys import ScryptCost

from numbergoup.games.cabinets import Cabinet
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.shelf.fortune import BACK_SETTING, SPEC

CHEAP = ScryptCost(n=2**10)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class FortunePageTests(unittest.TestCase):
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
        self.window.open_game(Cabinet.FORTUNE)
        self.app.processEvents()
        self.page = present(self.window.pages).game
        self.view = self.page.view

    def game(self) -> Reading:
        game = self.view.game
        assert isinstance(game, Reading)
        return game

    def at(self, spot: tuple[float, float]) -> QPoint:
        x, y = self.view.fit().to_screen(*spot)
        return QPoint(round(x), round(y))

    def test_it_opens_on_klondike_at_the_characters_level(self) -> None:
        self.assertEqual(self.game().rules.columns, 7)
        self.assertEqual(self.game().teller.level, 1)
        self.assertEqual(self.page.bar.score_caption.text(), "MOVES")
        self.assertIn("drag it", self.page.controls.text())
        self.assertFalse(self.view.grab().isNull())

    def test_a_click_on_the_stock_turns_a_card(self) -> None:
        game = self.game()
        stock = game.layout.box(game.layout.spots[Place(Kind.STOCK)])
        QTest.mouseClick(self.view, Qt.MouseButton.LeftButton, pos=self.at(stock.middle))
        self.assertEqual(len(game.table[Place(Kind.WASTE)].cards), 1)

    def test_a_card_is_dragged_to_a_cell_and_undone(self) -> None:
        self.page.pick("freecell")
        game = self.game()
        dealt = game.table
        column, cell = Place(Kind.COLUMN, 0), Place(Kind.CELL, 2)
        card = dealt[column].cards[-1]
        start = game.layout.box(game.layout.corners(dealt, column)[-1]).middle
        end = game.layout.box(game.layout.spots[cell]).middle
        left = Qt.MouseButton.LeftButton
        QTest.mousePress(self.view, left, pos=self.at(start))
        QTest.mouseMove(self.view, self.at((start[0], start[1] - 10)))
        QTest.mouseMove(self.view, self.at(end))
        QTest.mouseRelease(self.view, left, pos=self.at(end))
        self.assertEqual(game.table[cell].cards, (card,))
        self.view.setFocus()
        QTest.keyClick(self.view, Qt.Key.Key_Z)
        self.assertEqual(game.table, dealt)

    def test_the_card_back_picked_is_kept(self) -> None:
        self.game().teller.keep("moon")
        self.assertEqual(self.book.setting(BACK_SETTING, ""), "moon")
        self.page.pick("klondike3")
        self.assertEqual(self.game().teller.back, "moon")

    def test_a_win_is_noted_on_its_card(self) -> None:
        game = self.game()
        game.start()
        for _ in range(3):
            self.view.tick(0.5)
        game.won = True
        game.end()
        self.view.tick(0.05)
        self.window.close_game()
        cards = present(self.window.panels).side_quests.cards
        card = next(card for card in cards if card.cabinet is Cabinet.FORTUNE)
        self.assertEqual(card.note.text(), "1 won  ·  1 played")
        board = self.book.arcade.scores().board(Cabinet.FORTUNE, "klondike", SPEC.ranking)
        self.assertAlmostEqual(present(board.best).seconds, game.seconds, delta=0.1)


if __name__ == "__main__":
    unittest.main()
