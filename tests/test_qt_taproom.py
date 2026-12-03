"""Tests for the Taproom's panel and page in the Qt main window, run offscreen."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtWidgets import QApplication
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.games.taproom import Room
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.tavern import PanelKind
from numbergoup.vault import ScryptCost

CHEAP = ScryptCost(n=2**10)
PASSWORD = "correct horse"
START = datetime(2026, 12, 3, 8, 0, tzinfo=UTC)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class TaproomWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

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
        panel = self.window.taproom
        self.assertIs(self.window.grid.slots[PanelKind.TAPROOM].panel, panel)
        self.assertTrue(panel.isVisible())
        self.assertIn("0", panel.coin.text())
        self.earn("Swim across the bay")
        self.assertIn("40", panel.coin.text(), "finishing a task pays coin at once")

    def test_collecting_takings_from_the_panel(self) -> None:
        panel = self.window.taproom
        self.assertFalse(panel.takings.collect.isEnabled(), "nothing waiting yet")
        self.now += timedelta(hours=4)
        panel.refresh()
        self.assertTrue(panel.takings.collect.isEnabled())
        self.assertIn("8", panel.takings.collect.text())
        panel.takings.collect.click()
        self.assertIn("8", panel.coin.text())
        self.assertFalse(panel.takings.collect.isEnabled())
        self.assertIn("Collected", self.window._status.text())

    def test_the_page_opens_shows_the_rooms_and_builds_one(self) -> None:
        self.window.taproom.open.click()
        page = self.window.taproom_page
        self.assertTrue(self.window.taproom_open)
        self.assertTrue(page.isVisible())
        self.assertFalse(self.window.grid.isVisible(), "the page takes the panels' place")
        self.assertEqual([card.room for card in page.cards], list(Room))
        garden = page.cards[0]
        self.assertFalse(garden.build.isEnabled(), "no coin yet")
        self.assertIn("costs 40 coin", garden.reason.text())

        self.earn("Swim across the bay")
        garden = page.cards[0]
        self.assertTrue(garden.build.isEnabled())
        garden.build.click()
        garden = page.cards[0]
        self.assertIsNone(garden.build, "built")
        self.assertIn("is built", self.window._status.text())
        self.assertIn("0", page.coin.text())
        forge = page.cards[1]
        self.assertIn("Hearth level 4", forge.reason.text())

    def test_back_unlock_mode_and_a_new_theme_return_to_the_panels(self) -> None:
        self.window.open_taproom()
        self.window.taproom_page.back.click()
        self.assertFalse(self.window.taproom_open)
        self.assertTrue(self.window.grid.isVisible())
        self.window.open_taproom()
        self.window.set_unlocked(True)
        self.assertFalse(self.window.taproom_open, "Unlock Mode arranges the panels")
        self.window.set_unlocked(False)
        self.window.open_taproom()
        self.window.toggle_theme()
        self.app.processEvents()
        self.assertFalse(self.window.taproom_open)
        self.assertIsNotNone(self.window.taproom)


if __name__ == "__main__":
    unittest.main()
