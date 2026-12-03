"""Tests for the Forge's page and the Taproom's upgrades in the Qt main window, run offscreen."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path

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

from checks import present

from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.games.forge import STRIKES, Metal, Quality
from numbergoup.games.taproom import Room
from numbergoup.games.upgrades import Upgrade
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.vault import ScryptCost

CHEAP = ScryptCost(n=2**10)
PASSWORD = "correct horse"
START = datetime(2026, 12, 3, 8, 0, tzinfo=UTC)
TITLES = iter(f"Finish chapter {n} of the long report" for n in range(1000))


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class ForgeWindowTests(unittest.TestCase):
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

    def earn(self, tasks: int) -> None:
        for _ in range(tasks):
            task = self.book.tasks.add(next(TITLES), Rarity.LEGENDARY, (Skill.WITS,))
            self.window.call(self.book.tasks.log, task.id)

    def build_forge(self) -> None:
        self.earn(3)
        self.book.taproom.buy(Room.FORGE)

    def forge_a_piece(self, *, hit: bool = True) -> None:
        page = present(self.window.forge_page)
        page.act()
        for _ in range(STRIKES):
            centre = present(page.round).centre
            page.strike(centre if hit else (centre + 0.5) % 1.0)

    def test_the_forge_opens_from_its_room_once_built(self) -> None:
        self.window.open_forge()
        self.assertFalse(self.window.forge_open, "not built yet")
        self.assertIn("Build the Forge", present(self.window._status).text())
        self.build_forge()
        self.window.open_taproom()
        card = present(self.window.taproom_page).cards[1]
        self.assertIs(card.room, Room.FORGE)
        present(card.enter).click()
        self.assertTrue(self.window.forge_open)
        page = present(self.window.forge_page)
        self.assertTrue(page.metal_buttons[Metal.IRON].isChecked())
        self.assertFalse(page.metal_buttons[Metal.STEEL].isEnabled(), "needs Might 5")
        self.assertIn("0 of 3", page.today_text.text())
        page.back.click()
        self.assertTrue(self.window.taproom_open, "back to the Taproom")

    def test_five_strikes_make_a_piece_and_fittings(self) -> None:
        self.build_forge()
        self.window.open_forge()
        page = present(self.window.forge_page)
        QTest.keyClick(page, Qt.Key.Key_Space)
        self.assertIsNotNone(page.round, "Space starts a round")
        self.assertTrue(page.anvil.moving)
        self.assertFalse(page.metal_buttons[Metal.IRON].isEnabled(), "no changing mid-round")
        for _ in range(STRIKES):
            page.strike(present(page.round).centre)
        self.assertTrue(present(page.round).done)
        self.assertFalse(page.anvil.moving)
        self.assertEqual(page.pips[0].property("score"), "sweet")
        self.assertIn("masterwork iron", page.result.text())
        self.assertIn("Forged!", present(self.window._status).text())
        self.assertIn("3 fittings", page.fittings.text())
        self.assertIn("1 of 3", page.today_text.text())
        self.assertEqual(self.book.forge.state().fittings, 3)

    def test_misses_spoil_a_piece_and_the_day_limit_makes_practice(self) -> None:
        self.build_forge()
        self.window.open_forge()
        page = present(self.window.forge_page)
        self.forge_a_piece(hit=False)
        self.assertIn("Spoiled", page.result.text())
        self.assertEqual(page.pips[0].property("score"), "miss")
        self.assertEqual(self.book.forge.state().made_today, 0)
        for _ in range(3):
            self.forge_a_piece()
        self.assertIn("practice", page.today_text.text())
        self.forge_a_piece()
        self.assertIn("Practice", page.result.text())
        self.assertEqual(self.book.forge.state().made_today, 3, "practice keeps nothing")

    def test_space_strikes_even_with_a_button_focused_and_leaving_drops_a_round(self) -> None:
        self.build_forge()
        self.window.open_forge()
        page = present(self.window.forge_page)
        page.back.setFocus()
        QTest.keyClick(page.back, Qt.Key.Key_Space)
        self.assertTrue(self.window.forge_open, "Space didn't press Back")
        self.assertIsNotNone(page.round)
        page.back.click()
        self.assertIsNone(page.round, "the round was dropped")
        self.assertFalse(page.anvil.moving)

    def test_fitting_an_upgrade_on_the_taproom_page(self) -> None:
        self.build_forge()
        self.earn(2)
        for quality in (Quality.MASTERWORK, Quality.ROUGH):
            self.book.forge.keep(Metal.IRON, quality)
        self.window.open_taproom()
        page = present(self.window.taproom_page)
        self.assertIn("4 fittings", page.fittings.text())
        self.assertEqual([card.upgrade for card in page.upgrade_cards], list(Upgrade))
        barrels = page.upgrade_cards[0]
        self.assertTrue(present(barrels.fit).isEnabled())
        self.assertFalse(
            present(page.upgrade_cards[1].fit).isEnabled(), "the cellar needs 8 fittings"
        )
        present(barrels.fit).click()
        self.assertIn("Oak barrels fitted", present(self.window._status).text())
        self.assertIsNone(page.upgrade_cards[0].fit, "fitted")
        self.assertIn("0 fittings", page.fittings.text())


if __name__ == "__main__":
    unittest.main()
