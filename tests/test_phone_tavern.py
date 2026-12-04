"""Tests for the phone's Tavern: the companion's Tavern actions and the Tavern tab.

The page is a stand-in (see ``phone_fakes``); nothing here needs a phone.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import flet as ft
    from phone_fakes import FakeHost, texts
except ImportError:  # the phone UI is optional on the desktop
    ft = None  # type: ignore[assignment]

from numbergoup.domain.errors import UserError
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

    def test_what_the_phone_collects_reaches_the_computer(self) -> None:
        self.companion.tavern()
        self.now += timedelta(hours=3)
        collected = self.companion.collect()
        self.companion.lock()  # reopened as it was saved
        desktop = Book(self.companion.store.unlock(self.companion.profiles()[0].id, PASSWORD))
        self.addCleanup(desktop.close)
        self.assertEqual(desktop.taproom.coin(), collected)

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
        self.assertTrue(any("0 waiting" in t for t in shown))
        self.assertTrue(self.screen.collect_button.disabled)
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


if __name__ == "__main__":
    unittest.main()
