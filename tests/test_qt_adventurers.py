"""Tests for the Adventurers' board page and trophies in the Qt main window, offscreen."""

from __future__ import annotations

import os
import random
import sys
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING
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

from numbergoup.games.adventurers import SCENES, Destination, Trip
from numbergoup.games.taproom import Room
from numbergoup.games.upgrades import Upgrade
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.vault import ScryptCost

if TYPE_CHECKING:
    from numbergoup.ui_qt.games.adventurers.page import AdventurersPage

CHEAP = ScryptCost(n=2**10)
START = datetime(2026, 12, 3, 8, 0, tzinfo=UTC)


def sure_trip(destination: Destination = Destination.MILL) -> Trip:
    """A trip whose bold ways all come off (every roll is under the luck)."""
    return Trip(destination, SCENES[: destination.stops], (0.0,) * destination.stops, 0.5)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class AdventurersWindowTests(unittest.TestCase):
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

    def open_board(self) -> AdventurersPage:
        self.window.open_adventurers()
        self.assertTrue(self.window.adventurers_open)
        return present(self.window.adventurers_page)

    def test_the_board_opens_from_its_room_card_and_esc_goes_back(self) -> None:
        self.window.open_taproom()
        cards = present(self.window.taproom_page).cards
        next(c for c in cards if c.room is Room.BOARD).enter.click()
        self.assertTrue(self.window.adventurers_open)
        page = present(self.window.adventurers_page)
        QTest.keyClick(page, Qt.Key.Key_Escape)
        self.assertTrue(self.window.taproom_open)
        self.window.close_adventurers()  # not showing: nothing happens
        self.assertTrue(self.window.taproom_open)

    def test_setting_out_and_choosing_with_the_keys(self) -> None:
        page = self.open_board()
        self.assertIn("Ready for The old mill", page.heading.text())
        self.assertFalse(page.sure.isVisible())
        self.assertIn("No trips yet", page.chronicle.text())
        QTest.keyClick(page, Qt.Key.Key_Space)
        self.assertTrue(page.travelling)
        self.assertTrue(page.sure.isVisible())
        self.assertIn("stop 1 of 2", page.heading.text())
        self.assertEqual(page.action.text(), "Turn back")
        self.assertTrue(all(not b.isEnabled() for b in page.destination_buttons.values()))
        page.trip = sure_trip()
        page.refresh()
        self.assertIn("(sure: 1)", page.sure.text())
        self.assertIn("(bold: 2 or none)", page.bold.text())
        QTest.keyClick(page, Qt.Key.Key_1)
        QTest.keyClick(page, Qt.Key.Key_Space)  # under way: Space does nothing
        self.assertIn(SCENES[0].sure_text, page.story.text())
        QTest.keyClick(page, Qt.Key.Key_2)
        self.assertFalse(page.travelling)
        self.assertIn("Home from The old mill with", self.status())
        self.assertIn("3 trophies", page.result.text())
        self.assertIn("home again", page.heading.text())
        self.assertIn("The old mill", page.chronicle.text())
        self.assertIn(SCENES[1].bold_text, page.chronicle.text())
        self.assertIn("3 trophies", page.trophies.text())
        self.assertIn("1 of 2", page.today_text.text())
        self.assertEqual(page.action.text(), "Next trip (Space)")
        page.choose(bold=True)  # the trip is over: nothing happens
        self.assertEqual(self.book.adventurers.state().kept_today, 1)
        page.act()
        self.assertTrue(page.travelling, "the button sets out again")

    def test_turning_back_and_choosing_a_destination(self) -> None:
        page = self.open_board()
        for item in self.book.adventurers.state().destinations:
            button = page.destination_buttons[item.destination]
            self.assertEqual(button.property("locked"), item.reason is not None)
            self.assertIn(f"{item.destination.stops} stops", button.toolTip())
        page.set_out()
        page.pick(Destination.PEAK)  # not while a trip is under way
        self.assertIs(page.destination, Destination.MILL)
        page.act()
        self.assertIsNone(page.trip)
        self.assertIn("turned for home", page.result.text())
        page.turn_back()  # nothing under way: nothing to do
        page.choose(bold=False)  # no trip: nothing happens
        page.pick(Destination.PEAK)  # locked at this Kinship level: refresh puts it back
        self.assertIs(page.destination, Destination.MILL)
        self.assertEqual(self.book.setting("adventurers.destination", None), "peak")
        page.destination = Destination.PEAK  # as if Kinship had dropped since it was chosen
        page.set_out()
        self.assertIsNone(page.trip)
        self.assertIn("Kinship level 12", self.status())

    def test_after_the_daily_limit_trips_are_practice(self) -> None:
        page = self.open_board()
        for _ in range(self.book.adventurers.state().daily_trips):
            trip = sure_trip()
            while not trip.done:
                trip.choose(bold=False)
            self.book.adventurers.keep(trip)
        page.refresh()
        self.assertIn("are done: more are practice", page.today_text.text())
        trophies = self.book.adventurers.state().trophies
        page.trip = sure_trip()
        page.choose(bold=False)
        page.choose(bold=False)
        self.assertIn("Practice: 🏆 2 trophies found.", page.result.text())
        self.assertEqual(self.book.adventurers.state().trophies, trophies)
        self.now += timedelta(days=1)
        page.refresh()
        self.assertIn("0 of", page.today_text.text())

    def test_problems_are_reported_and_change_nothing(self) -> None:
        from numbergoup.domain.errors import UserError

        page = self.open_board()
        board = self.book.adventurers
        heading = page.kinship_text.text()
        with (
            mock.patch.object(board, "state", side_effect=OSError("disk")),
            mock.patch("numbergoup.ui_qt.app.QApplication.beep"),
        ):
            page.refresh()  # the page keeps what it showed
        self.assertEqual(page.kinship_text.text(), heading)
        page.trip = sure_trip()
        with (
            mock.patch.object(board, "keep", side_effect=UserError("Lost the map.")),
            mock.patch("numbergoup.ui_qt.app.QApplication.beep"),
        ):
            page.choose(bold=False)
            page.choose(bold=False)
        self.assertIn("Lost the map.", self.status())
        self.assertEqual(page.result.text(), "", "nothing claimed")
        self.assertEqual(board.state().kept_today, 0)

    def test_the_taproom_shows_trophies_and_what_upgrades_need(self) -> None:
        self.book.adventurers.keep(_finished(random.Random(2)))
        self.window.open_taproom()
        page = present(self.window.taproom_page)
        self.assertIn("2 trophies from the board", page.fittings.text())
        self.assertIn("what the games make", page.upgrades_note.text())
        from numbergoup.ui_qt.games.adventurers.look import destination_text
        from numbergoup.ui_qt.games.taproom.look import trophies_text
        from numbergoup.ui_qt.games.taproom.upgrade_card import price_text

        self.assertIn("4 trophies", price_text(Upgrade.TROPHY_WALL))
        self.assertNotIn("troph", price_text(Upgrade.SIGN))
        self.assertEqual(trophies_text(1), "🏆 1 trophy")
        self.assertNotIn("plus", destination_text(Destination.MILL))
        self.assertIn("plus 🏆 4 trophies", destination_text(Destination.PEAK))


def _finished(rng: random.Random) -> Trip:
    trip = Trip.start(Destination.MILL, 1, rng)
    while not trip.done:
        trip.choose(bold=False)
    return trip


if __name__ == "__main__":
    unittest.main()
