"""Tests for Minesweeper's page: clicks, flags, difficulties and the best time, run offscreen."""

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

from numbergoup.games.arcade.core import Phase
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.mines import Level, Mines
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.vault import ScryptCost

CHEAP = ScryptCost(n=2**10)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class MinesPageTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def setUp(self) -> None:
        from numbergoup.ui_qt.app import MainWindow

        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        database, _ = ProfileStore(Path(self._dir.name), cost=CHEAP).create("Jim", "correct horse")
        self.book = Book(database)
        self.window = MainWindow(self.book)
        self.window.resize(1600, 1000)
        self.window.show()
        self.addCleanup(lambda: self.window.close() if self.window.isVisible() else None)
        self.app.processEvents()
        self.window.open_game(Cabinet.MINES)
        self.app.processEvents()
        self.page = present(self.window.pages).game
        self.view = self.page.view

    def game(self) -> Mines:
        game = self.view.game
        assert isinstance(game, Mines)
        return game

    def click(self, cell: tuple[int, int], *, right: bool = False) -> None:
        point = self.view.fit().to_screen(cell[0] + 0.5, cell[1] + 0.5)
        button = Qt.MouseButton.RightButton if right else Qt.MouseButton.LeftButton
        QTest.mouseClick(self.view, button, pos=QPoint(round(point.x()), round(point.y())))

    def status(self) -> str:
        return present(self.window._status).text()

    def test_it_opens_at_beginner_with_the_mines_counter(self) -> None:
        self.assertEqual((self.game().level, self.view.variant), (Level.BEGINNER, "beginner"))
        self.assertEqual(self.page.bar.score_caption.text(), "MINES LEFT")
        self.assertEqual(self.page.bar.score.text(), "10")
        self.assertEqual(self.page.bar.best_caption.text(), "BEST TIME")
        self.assertEqual(self.page.bar.best.text(), "–")
        self.assertEqual(list(self.page.bar.variant_buttons), [lv.key for lv in Level])
        self.assertTrue(self.page.bar.variant_buttons["beginner"].isChecked())
        self.assertEqual(self.view.note(), "", "no banner over the field")
        self.assertIn("right-click to flag", self.page.controls.text())

    def test_clicking_uncovers_and_right_clicking_flags(self) -> None:
        self.click((0, 8), right=True)
        self.assertEqual(self.game().flags, {(0, 8)})
        self.view.tick(0.1)
        self.assertEqual(self.page.bar.score.text(), "9")
        self.assertIs(self.game().phase, Phase.READY, "a flag doesn't start the clock")
        self.click((4, 4))
        self.assertIs(self.game().phase, Phase.PLAYING)
        self.assertIn((4, 4), self.game().uncovered)
        self.assertNotIn((4, 4), self.game().mines)
        self.assertFalse(self.view.grab().isNull())

    def test_a_mine_ends_it_and_shows_the_field(self) -> None:
        self.click((4, 4))
        mine = min(self.game().mines)
        self.click(mine)
        self.view.tick(0.02)
        self.assertTrue(self.game().over)
        self.assertEqual(self.status(), "Game over. Better luck next time.")
        self.assertEqual(self.page.bar.best.text(), "–", "a loss sets no time")
        self.assertEqual(self.view.note(), "", "no banner hides the field")
        self.assertFalse(self.view.grab().isNull(), "the mines and wrong flags draw")
        self.assertEqual(self.book.arcade.scores().plays(Cabinet.MINES), 1)

    def test_clearing_the_field_sets_a_best_time(self) -> None:
        self.click((4, 4))
        self.view.tick(0.25)
        self.view.tick(0.25)
        game = self.game()
        for cell in game.cells():
            if cell not in game.mines and cell not in game.uncovered:
                game.uncover(cell)
        self.view.tick(0.01)
        self.assertTrue(game.won)
        self.assertIn("a new best time", self.status())
        self.assertEqual(self.page.bar.best.text(), "0:00")
        self.assertAlmostEqual(self.book.arcade.fastest(Cabinet.MINES, "beginner") or 0, 0.5)
        self.assertEqual(self.page.bar.score.text(), "0", "every mine flagged")

    def test_picking_a_difficulty_starts_one_and_is_remembered(self) -> None:
        self.page.bar.variant_buttons["expert"].click()
        self.assertEqual(self.game().level, Level.EXPERT)
        self.assertEqual(self.page.bar.score.text(), "99")
        self.assertTrue(self.page.bar.variant_buttons["expert"].isChecked())
        self.page.bar.again.click()
        self.assertEqual(self.game().level, Level.EXPERT, "New game keeps the difficulty")
        self.window.close_game()
        self.window.open_game(Cabinet.MINES)
        self.assertEqual(self.game().level, Level.EXPERT, "remembered")
        self.assertEqual(self.book.setting("arcade.mines.variant", ""), "expert")

    def test_a_pause_hides_the_field(self) -> None:
        self.click((4, 4))
        playing = self.view.grab().toImage()
        self.view.set_paused(True)
        self.assertNotEqual(self.view.grab().toImage(), playing, "the numbers are hidden")
        self.view.set_paused(False)
        self.assertEqual(self.view.grab().toImage(), playing)

    def test_the_card_counts_wins(self) -> None:
        self.click((4, 4))
        self.click(min(self.game().mines))
        self.view.tick(0.02)
        self.window.close_game()
        cards = present(self.window.pages).taproom.cards
        card = next(card for card in cards if card.cabinet is Cabinet.MINES)
        self.assertEqual(card.note.text(), "0 won  ·  1 played")


if __name__ == "__main__":
    unittest.main()
