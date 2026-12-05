"""Tests for the Taproom's panel and page in the Qt main window, run offscreen."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtWidgets import QApplication
    from qt_fakes import qt_app
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from checks import present

from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.games.cabinets import Cabinet
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.tavern import PanelKind
from numbergoup.vault import ScryptCost

CHEAP = ScryptCost(n=2**10)
PASSWORD = "correct horse"
START = datetime(2026, 12, 3, 8, 0, tzinfo=UTC)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class TaproomWindowTests(unittest.TestCase):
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
        self.window = MainWindow(self.book)
        self.window.resize(1900, 1000)
        self.window.show()
        self.app.processEvents()
        self.addCleanup(lambda: self.window.close() if self.window.isVisible() else None)

    def earn(self, title: str) -> None:
        task = self.book.tasks.add(title, Rarity.LEGENDARY, (Skill.MIGHT,))
        self.window.call(self.book.tasks.log, task.id)

    def test_the_panel_is_in_the_tavern(self) -> None:
        panel = present(self.window.panels).taproom
        self.assertIs(present(self.window.panels).grid.slots[PanelKind.TAPROOM].panel, panel)
        self.assertTrue(panel.isVisible())
        self.assertIn("0", panel.coin.text())
        self.earn("Swim across the bay")
        self.assertIn("40", panel.coin.text(), "finishing a task pays coin at once")

    def test_collecting_takings_from_the_panel(self) -> None:
        panel = present(self.window.panels).taproom
        self.assertFalse(panel.takings.collect.isEnabled(), "nothing waiting yet")
        self.now += timedelta(hours=4)
        panel.refresh()
        self.assertTrue(panel.takings.collect.isEnabled())
        self.assertIn("8", panel.takings.collect.text())
        panel.takings.collect.click()
        self.assertIn("8", panel.coin.text())
        self.assertFalse(panel.takings.collect.isEnabled())
        self.assertIn("Collected", present(self.window._status).text())

    def test_the_page_opens_and_shows_every_game(self) -> None:
        present(self.window.panels).taproom.open.click()
        page = present(self.window.pages).taproom
        self.assertTrue(self.window.taproom_open)
        self.assertTrue(page.isVisible())
        self.assertFalse(
            present(self.window.panels).grid.isVisible(), "the page takes the panels' place"
        )
        self.assertEqual([card.cabinet for card in page.cards], list(Cabinet))
        notes = dict.fromkeys(Cabinet, "Not played yet")
        notes[Cabinet.SHED] = "Nothing planted yet"
        for card in page.cards:
            self.assertTrue(card.play.isEnabled(), "every game is built")
            self.assertEqual(card.note.text(), notes[card.cabinet])
        self.assertIn("Upgrades raise it", page.rate.text())

    def test_a_game_not_built_yet_says_so(self) -> None:
        from numbergoup.ui_qt.arcade import shelf

        self.window.open_taproom()
        with mock.patch.dict(shelf.SHELF):  # (every game is built now: take one off the shelf)
            del shelf.SHELF[Cabinet.STORE]
            self.window.open_game(Cabinet.STORE)
        self.assertTrue(self.window.taproom_open, "stays on the Taproom")
        self.assertIn("coming soon", present(self.window._status).text())

    def test_back_unlock_mode_and_a_new_theme_return_to_the_panels(self) -> None:
        self.window.open_taproom()
        present(self.window.pages).taproom.back.click()
        self.assertFalse(self.window.taproom_open)
        self.assertTrue(present(self.window.panels).grid.isVisible())
        self.window.open_taproom()
        self.window.set_unlocked(True)
        self.assertFalse(self.window.taproom_open, "Unlock Mode arranges the panels")
        self.window.set_unlocked(False)
        self.window.open_taproom()
        self.window.toggle_theme()
        self.app.processEvents()
        self.assertFalse(self.window.taproom_open)
        self.assertIsNotNone(self.window.panels)

    def test_old_pages_stop_ticking_on_a_new_theme_and_on_closing(self) -> None:
        from PySide6.QtCore import QTimer

        old = present(self.window.centralWidget())
        self.window.toggle_theme()
        self.assertFalse(any(timer.isActive() for timer in old.findChildren(QTimer)))
        current = present(self.window.centralWidget())
        self.assertTrue(any(timer.isActive() for timer in current.findChildren(QTimer)))
        self.window.close()
        self.assertFalse(any(timer.isActive() for timer in current.findChildren(QTimer)))


if __name__ == "__main__":
    unittest.main()
