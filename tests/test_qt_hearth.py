"""Tests for the hearth fire's page and warmth in the Qt main window, offscreen."""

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
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from qt_fakes import qt_app
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from checks import present

from numbergoup.games.taproom import Room
from numbergoup.games.upgrades import Upgrade
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.vault import ScryptCost

CHEAP = ScryptCost(n=2**10)
START = datetime(2026, 12, 3, 8, 0, tzinfo=UTC)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class HearthWindowTests(unittest.TestCase):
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
        self.window.resize(1900, 1000)
        self.window.show()
        self.app.processEvents()
        self.addCleanup(lambda: self.window.close() if self.window.isVisible() else None)

    def status(self) -> str:
        return present(self.window._status).text()

    def test_the_hearth_opens_from_its_room_card_and_esc_goes_back(self) -> None:
        self.window.open_taproom()
        cards = present(self.window.taproom_page).cards
        next(c for c in cards if c.room is Room.HEARTH).enter.click()
        self.assertTrue(self.window.hearth_open)
        page = present(self.window.hearth_page)
        QTest.keyClick(page, Qt.Key.Key_Escape)
        self.assertTrue(self.window.taproom_open)
        self.window.close_hearth()  # not showing: nothing happens
        self.assertTrue(self.window.taproom_open)

    def test_stoking_lights_the_fire_and_it_burns_down(self) -> None:
        from numbergoup.ui_qt.games.hearth.look import HEARTH_ICON, OUT_ICON

        self.window.open_hearth()
        page = present(self.window.hearth_page)
        self.assertIn("The fire is out", page.status.text())
        self.assertEqual((page.fire.text(), page.bar.value()), (OUT_ICON, 0))
        self.assertIn("Hearth level", page.level.text())
        self.assertIn("0 warmth", page.warmth.text())
        QTest.keyClick(page, Qt.Key.Key_Space)
        self.assertIn("The fire is stoked: it burns for 4h 00m", self.status())
        self.assertIn("Burning: 4h 00m left", page.status.text())
        self.assertEqual((page.fire.text(), page.bar.value()), (HEARTH_ICON, 1000))
        self.now += timedelta(hours=2)
        page.refresh()
        self.assertEqual(page.bar.value(), 500)
        self.assertIn("2 warmth", page.warmth.text())
        self.now += timedelta(hours=3)
        page.refresh()
        self.assertIn("The fire is out", page.status.text())
        page.stoke_button.click()
        self.assertTrue(self.book.hearth.state().burning)

    def test_a_problem_is_reported_and_changes_nothing(self) -> None:
        from numbergoup.domain.errors import UserError

        self.window.open_hearth()
        page = present(self.window.hearth_page)
        level = page.level.text()
        with (
            mock.patch.object(self.book.hearth, "stoke", side_effect=UserError("Damp wood.")),
            mock.patch("numbergoup.ui_qt.app.QApplication.beep"),
        ):
            page.stoke()
        self.assertIn("Damp wood.", self.status())
        self.assertFalse(self.book.hearth.state().burning)
        with (
            mock.patch.object(self.book.hearth, "state", side_effect=OSError("disk")),
            mock.patch("numbergoup.ui_qt.app.QApplication.beep"),
        ):
            page.refresh()  # the page keeps what it showed
        self.assertEqual(page.level.text(), level)

    def test_the_taproom_shows_warmth_and_what_upgrades_need(self) -> None:
        self.book.hearth.stoke()
        self.now += timedelta(hours=3)
        self.window.open_taproom()
        page = present(self.window.taproom_page)
        self.assertIn("3 warmth from the hearth", page.fittings.text())
        from numbergoup.ui_qt.games.taproom.upgrade_card import price_text

        self.assertIn("12 warmth", price_text(Upgrade.RUGS))
        self.assertNotIn("warmth", price_text(Upgrade.BARRELS))


if __name__ == "__main__":
    unittest.main()
