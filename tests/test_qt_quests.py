"""Tests for the Side Quests panel and the coin in the Qt main window, run offscreen."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from qt_fakes import qt_app
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from checks import present, unlock
from sealbox.keys import ScryptCost

from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.games.cabinets import Cabinet
from numbergoup.palette import Background, Highlight
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.square.layout import Size

CHEAP = ScryptCost(n=2**10)
PASSWORD = "correct horse"
START = datetime(2026, 12, 3, 8, 0, tzinfo=UTC)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class SideQuestsWindowTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def setUp(self) -> None:
        from numbergoup.ui_qt.app import MainWindow

        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        store = ProfileStore(Path(self._dir.name), cost=CHEAP)
        database, _ = store.create("Jim", PASSWORD)
        self.now = START
        self.book = Book(database, now=lambda: self.now)
        self.addCleanup(unlock(self.book))
        self.window = MainWindow(self.book)
        self.window.resize(1900, 1000)
        self.window.show()
        self.app.processEvents()
        self.addCleanup(lambda: self.window.close() if self.window.isVisible() else None)

    def earn(self, title: str) -> None:
        task = self.book.tasks.add(title, Rarity.LEGENDARY, (Skill.STRENGTH,))
        self.window.call(self.book.tasks.log, task.id)

    def test_the_panel_shows_every_game(self) -> None:
        panel = present(self.window.panels).side_quests
        self.assertIs(present(self.window.panels).grid.slots["taproom"].panel, panel)
        self.assertTrue(panel.isVisible())
        self.assertEqual([card.cabinet for card in panel.cards], list(Cabinet))
        notes = dict.fromkeys(Cabinet, "Not played yet")
        notes[Cabinet.SHED] = "Nothing planted yet"
        for card in panel.cards:
            self.assertTrue(card.ready, "every game is built")
            self.assertEqual(card.note.text(), notes[card.cabinet])
        self.window.set_unlocked(True)
        present(self.window.square_layout.arranger).choose_size("taproom", Size.SMALL)
        self.app.processEvents()
        self.assertGreater(panel.gallery.pages, 1, "small: a page of games at a time")

    def test_the_coin_is_in_the_title_bar(self) -> None:
        coin = present(self.window.title_bar).coin

        def shown() -> str:  # the number after the coin's picture
            return coin.text().rsplit(">", 1)[-1].strip()

        self.assertEqual(shown(), "0")
        self.earn("Swim across the bay")
        balance = self.book.coin.balance()
        self.assertGreater(balance, 0, "finishing a task pays coin")
        for _ in range(500):  # it counts up to the new amount, then stays
            if shown() == str(balance):
                break
            QTest.qWait(10)
        self.assertEqual(shown(), str(balance))

    def test_each_card_is_a_button_and_fits_inside_the_panel(self) -> None:
        panel = present(self.window.panels).side_quests
        view = panel.gallery.area
        for card in panel.cards:
            self.assertEqual(card.cursor().shape(), Qt.CursorShape.PointingHandCursor)
            self.assertEqual(card.focusPolicy(), Qt.FocusPolicy.StrongFocus)
        showing = [card for card in panel.cards if card.isVisible()]
        self.assertTrue(showing, "a page of games shows")
        for card in showing:
            self.assertLessEqual(card.height(), view.height(), card.cabinet.label)
            self.assertTrue(card.note.isVisible(), "the record shows, not cut off")
        self.window.set_unlocked(True)
        present(self.window.square_layout.arranger).choose_size("taproom", Size.SMALL)
        self.window.set_unlocked(False)
        self.app.processEvents()
        self.assertLessEqual(panel.cards[0].height(), view.height(), "small too")

    def test_enter_on_a_card_opens_its_game(self) -> None:
        card = present(self.window.panels).side_quests.cards[0]
        QTest.keyClick(card, Qt.Key.Key_Return)
        self.assertTrue(self.window.game_open)

    def test_a_press_let_go_off_the_card_opens_nothing(self) -> None:
        card = present(self.window.panels).side_quests.cards[0]
        QTest.mousePress(card, Qt.MouseButton.LeftButton)
        QTest.mouseRelease(card, Qt.MouseButton.LeftButton, pos=card.rect().bottomRight() * 2)
        self.assertFalse(self.window.game_open)

    def test_clicking_a_card_opens_a_game_and_back_returns_to_the_panels(self) -> None:
        card = present(self.window.panels).side_quests.cards[0]
        QTest.mouseClick(card, Qt.MouseButton.LeftButton)
        self.assertTrue(self.window.game_open)
        self.assertFalse(
            present(self.window.panels).grid.isVisible(), "the game takes the panels' place"
        )
        present(self.window.pages).game.back.click()
        self.assertFalse(self.window.game_open)
        self.assertTrue(present(self.window.panels).grid.isVisible())

    def test_a_game_not_built_yet_says_so(self) -> None:
        from numbergoup import shelf

        with mock.patch.dict(shelf.SHELF):  # (every game is built now: take one off the shelf)
            del shelf.SHELF[Cabinet.STORE]
            self.window.open_game(Cabinet.STORE)
        self.assertFalse(self.window.game_open, "stays on the panels")
        self.assertIn("coming soon", present(self.window._status).text())

    def test_unlock_mode_and_a_new_theme_return_to_the_panels(self) -> None:
        self.window.open_game(Cabinet.MINES)
        self.window.set_unlocked(True)
        self.assertFalse(self.window.game_open, "Unlock Mode arranges the panels")
        self.window.set_unlocked(False)
        self.window.open_game(Cabinet.MINES)
        self.window.set_theme(Background.ABYSS, Highlight.ARCANE)
        self.app.processEvents()
        self.assertFalse(self.window.game_open)
        self.assertIsNotNone(self.window.panels)

    def test_old_pages_stop_ticking_on_a_new_theme_and_on_closing(self) -> None:
        from PySide6.QtCore import QTimer

        self.window.open_game(Cabinet.SHED)  # the shed looks again every second
        old = present(self.window.centralWidget())
        self.assertTrue(any(timer.isActive() for timer in old.findChildren(QTimer)))
        self.window.set_theme(Background.ABYSS, Highlight.ARCANE)
        self.assertFalse(any(timer.isActive() for timer in old.findChildren(QTimer)))
        self.window.open_game(Cabinet.SHED)
        current = present(self.window.centralWidget())
        self.assertTrue(any(timer.isActive() for timer in current.findChildren(QTimer)))
        self.window.close()
        self.assertFalse(any(timer.isActive() for timer in current.findChildren(QTimer)))


if __name__ == "__main__":
    unittest.main()
