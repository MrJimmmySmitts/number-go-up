"""Tests for the phone's Tavern: the companion's Tavern actions and the Tavern tab.

The page is a stand-in (see ``phone_fakes``); nothing here needs a phone.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import flet as ft
    from phone_fakes import FakeHost, find, fire, texts
except ImportError:  # the phone UI is optional on the desktop
    ft = None  # type: ignore[assignment]

from numbergoup.domain.errors import UserError
from numbergoup.games.garden import Seed
from numbergoup.games.hearth import burn_hours
from numbergoup.service.book import Book
from numbergoup.ui_mobile.companion import Companion
from numbergoup.vault import ScryptCost

TODAY = date(2026, 12, 3)
START = datetime(2026, 12, 3, 8, 0, tzinfo=UTC)
PASSWORD = "correct horse battery"  # a test profile's password
QUICK = ScryptCost(n=2**10)


class TavernTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.now = START
        self.companion = Companion(
            Path(self._dir.name), cost=QUICK, clock=lambda: TODAY, now=lambda: self.now
        )
        self.addCleanup(self.companion.lock)
        database, _code = self.companion.store.create("Allo", PASSWORD)
        database.close()
        self.companion.unlock(self.companion.profiles()[0].id, PASSWORD)
        self.changes = 0

        def changed() -> None:
            self.changes += 1

        self.companion.changed = changed


class CompanionTavernTests(TavernTestCase):
    def test_takings_wait_then_are_collected(self) -> None:
        tavern = self.companion.tavern()  # founds the Taproom
        self.assertEqual((tavern.taproom.waiting, tavern.taproom.coin), (0, 0))
        self.assertEqual(self.companion.collect(), 0)
        self.now += timedelta(hours=3)
        waiting = self.companion.tavern().taproom.waiting
        self.assertGreater(waiting, 0)
        self.assertEqual(self.companion.collect(), waiting)
        self.assertEqual(self.companion.tavern().taproom.coin, waiting)
        self.assertEqual(self.changes, 2, "each action asks for a sync")

    def test_planting_harvesting_and_stoking(self) -> None:
        self.companion.plant(0, Seed.MINT)
        with self.assertRaises(UserError):
            self.companion.plant(0, Seed.MINT)  # already growing
        self.assertEqual(self.companion.harvest_all(), [])
        self.now += timedelta(days=1)
        self.assertEqual(self.companion.tavern().garden.ready, 1)
        self.assertEqual(self.companion.harvest_all(), [Seed.MINT])
        self.assertGreater(self.companion.tavern().garden.kitchen_bonus, 0)
        level = self.companion.tavern().hearth.hearth_level
        self.assertEqual(self.companion.stoke(), timedelta(hours=burn_hours(level)))
        self.assertTrue(self.companion.tavern().hearth.burning)

    def test_what_the_phone_does_reaches_the_computer(self) -> None:
        self.companion.plant(1, Seed.MINT)
        self.companion.stoke()
        self.companion.lock()  # reopened as it was saved
        desktop = Book(self.companion.store.unlock(self.companion.profiles()[0].id, PASSWORD))
        self.addCleanup(desktop.close)
        self.assertIsNotNone(desktop.garden.garden().growing.get(1))
        self.assertIsNotNone(desktop.hearth.hearth().last)

    def test_nothing_without_an_open_profile(self) -> None:
        self.companion.lock()
        with self.assertRaisesRegex(UserError, "Unlock"):
            self.companion.tavern()


@unittest.skipIf(ft is None, "Flet isn't installed")
class TavernScreenTests(TavernTestCase):
    def setUp(self) -> None:
        super().setUp()
        from numbergoup.ui_mobile.views.tavern_view import TavernScreen

        self.host = FakeHost(self.companion)
        self.screen = TavernScreen(self.host)
        self.screen.refresh()

    def shown(self) -> list[str]:
        return texts(self.screen.control)

    def test_a_new_tavern(self) -> None:
        from numbergoup.ui_mobile.views.tavern_view import ON_THE_COMPUTER

        shown = self.shown()
        self.assertIn(ON_THE_COMPUTER, shown)
        self.assertIn("Plot 1: empty", shown)
        self.assertTrue(any(t.startswith("Another plot opens at Vigour level") for t in shown))
        self.assertTrue(any("0 warmth" in t for t in shown))
        self.assertTrue(any("The fire is out" in t for t in shown))
        self.assertTrue(self.screen.collect_button.disabled)
        self.assertTrue(self.screen.harvest_button.disabled)
        self.host.page.update.assert_called()

    def test_collecting(self) -> None:
        self.now += timedelta(hours=3)
        self.screen.refresh()
        self.assertFalse(self.screen.collect_button.disabled)
        self.screen._collect()
        self.assertIn("Collected", self.host.toasts[-1])
        self.assertTrue(self.screen.collect_button.disabled)
        self.screen._collect()  # nothing waiting now
        self.assertEqual(self.host.toasts[-1], "Nothing to collect yet.")

    def test_planting_from_a_seed_button_then_harvesting(self) -> None:
        mint = find(self.screen.control, ft.OutlinedButton)
        mint.on_click(None)
        self.assertEqual(self.host.toasts[-1], "Planted mint.")
        self.assertTrue(any(t.startswith("🌿 Mint: ready in") for t in self.shown()))
        self.screen._harvest()
        self.assertEqual(self.host.toasts[-1], "Nothing is ready yet.")
        self.now += timedelta(days=1)
        self.screen.refresh()
        self.assertIn("🌿 Mint: ready to harvest", self.shown())
        self.assertEqual(self.screen.harvest_button.content, "Harvest (1)")
        fire(self.screen.harvest_button.on_click)
        self.assertIn("Harvested 1 mint", self.host.toasts[-1])
        self.assertIn("Plot 1: empty", self.shown())

    def test_stoking_and_a_problem(self) -> None:
        self.screen._stoke()
        self.assertIn("The fire is stoked: it burns for", self.host.toasts[-1])
        self.assertTrue(any(t.startswith("🔥 Burning") for t in self.shown()))
        with mock.patch.object(self.companion, "stoke", side_effect=UserError("Damp wood.")):
            self.screen._stoke()
        self.assertEqual(self.host.toasts[-1], "Damp wood.")
        with mock.patch.object(self.companion, "plant", side_effect=UserError("Frost.")):
            self.screen._plant(0, Seed.MINT)
        self.assertEqual(self.host.toasts[-1], "Frost.")

    def test_the_stars_show_when_a_constellation_blesses_the_taproom(self) -> None:
        tavern = self.companion.tavern()
        blessed = replace(tavern, taproom=replace(tavern.taproom, blessing_rate=1.0))
        with mock.patch.object(self.companion, "tavern", return_value=blessed):
            self.screen.refresh()
        self.assertIn("The stars: +1 coin an hour", self.shown())


if __name__ == "__main__":
    unittest.main()
