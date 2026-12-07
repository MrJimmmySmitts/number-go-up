"""Tests for the Garden Shed's page: picking up supplies, tending pots and harvesting."""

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
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from qt_fakes import qt_app
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from checks import present
from sealbox.keys import ScryptCost

from numbergoup.drawing.shed.layout import TOOLS, WIDE, Rect
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.shed.crops import Crop
from numbergoup.games.shed.shed import START_SEEDS
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book

CHEAP = ScryptCost(n=2**10)
START = datetime(2026, 12, 5, 8, 0, tzinfo=UTC)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class ShedPageTests(unittest.TestCase):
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
        self.now = START
        self.book = Book(database, now=lambda: self.now)
        self.window = MainWindow(self.book)
        self.window.resize(1600, 1000)
        self.window.show()
        self.addCleanup(lambda: self.window.close() if self.window.isVisible() else None)
        self.app.processEvents()
        self.window.open_game(Cabinet.SHED)
        self.app.processEvents()
        self.page = present(self.window.pages).shed
        self.view = self.page.view

    def click(self, rect: Rect, *, right: bool = False) -> None:
        point = self.view.fit().to_screen(rect.left + rect.width / 2, rect.top + rect.height / 2)
        button = Qt.MouseButton.RightButton if right else Qt.MouseButton.LeftButton
        QTest.mouseClick(self.view, button, pos=QPoint(round(point[0]), round(point[1])))

    def tool(self, key: str) -> None:
        index = next(i for i, tool in enumerate(TOOLS) if tool.key == key)
        self.click(WIDE.slots[index])

    def status(self) -> str:
        return present(self.window._status).text()

    def test_it_opens_in_place_of_the_panels(self) -> None:
        self.assertTrue(self.window.game_open)
        self.assertTrue(self.page.isVisible())
        self.assertIsNotNone(self.view.shed)
        self.assertIn("Click a supply to pick it up", self.page.controls.text())
        self.assertTrue(self.page.looking, "it keeps looking while open")
        QTest.keyClick(self.page, Qt.Key.Key_Escape)
        self.assertTrue(present(self.window.panels).grid.isVisible(), "back to the panels")
        self.assertFalse(self.page.looking, "and stops once it's gone")

    def test_supplies_are_picked_up_and_put_down(self) -> None:
        self.tool("water")
        self.assertEqual(present(self.view.held).key, "water")
        self.tool("water")
        self.assertIsNone(self.view.held, "a second click puts it back")
        self.tool("lettuce")
        self.click(present(WIDE.bench), right=True)
        self.assertIsNone(self.view.held, "a right-click puts it down")

    def test_planting_and_watering_a_row(self) -> None:
        self.tool("carrot")
        for stand in (2, 3):
            self.click(WIDE.stands[stand])
        shed = self.book.shed.state()
        self.assertEqual([shed.pots[s].crop for s in (2, 3)], [Crop.CARROT, Crop.CARROT])
        self.assertEqual(shed.seeds[Crop.CARROT], START_SEEDS - 2)
        self.assertEqual(self.view.selected, 3)
        self.tool("water")
        for stand in (2, 3):
            self.click(WIDE.stands[stand])
        self.assertTrue(all(self.book.shed.state().pots[s].water == 1.0 for s in (2, 3)))
        self.assertFalse(self.view.grab().isNull())

    def test_a_refusal_is_said(self) -> None:
        self.tool("water")
        self.click(WIDE.stands[0])
        self.assertIn("nothing planted there", self.status())

    def test_a_ripe_crop_is_harvested_with_empty_hands(self) -> None:
        self.tool("lettuce")
        self.click(WIDE.stands[5])
        self.tool("water")
        self.click(WIDE.stands[5])
        self.tool("water")
        self.now += timedelta(hours=Crop.LETTUCE.hours + 0.5)
        self.page.refresh()
        self.assertTrue(present(self.view.shed).pots[5].ripe)
        self.click(WIDE.stands[5])
        self.assertIn("Harvested a lettuce", self.status())
        self.assertEqual(self.book.shed.state().total_harvested, 1)
        self.window.close_game()
        cards = present(self.window.panels).quests[0].cards
        card = next(card for card in cards if card.cabinet is Cabinet.SHED)
        self.assertEqual(card.note.text(), "1 harvested  ·  0 growing")


if __name__ == "__main__":
    unittest.main()
