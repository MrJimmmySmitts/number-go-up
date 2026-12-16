"""Tests for the phone's Side Quests and coin: the companion's actions and the Side Quests tab.

The page is a stand-in (see ``phone_fakes``); nothing here needs a phone.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from checks import in_the_daytime

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import flet as ft
    from phone_fakes import FakeHost, fire, texts, walk
except ImportError:  # the phone UI is optional on the desktop
    ft = None  # type: ignore[assignment]

from sealbox.keys import ScryptCost

from numbergoup.domain.errors import UserError
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.coin import coin_for
from numbergoup.games.taproom import COLLECT, FOUND, GAME
from numbergoup.service.book import Book
from numbergoup.storage.ledger import LedgerStore
from numbergoup.ui_mobile.companion import Companion

TODAY = date(2026, 12, 3)
START = datetime(2026, 12, 3, 8, 0, tzinfo=UTC)
PASSWORD = "correct horse battery"  # a test profile's password
QUICK = ScryptCost(n=2**10)


class QuestsTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.now = START
        self.companion = Companion(
            Path(self._dir.name),
            cost=QUICK,
            clock=lambda: TODAY,
            now=lambda: self.now,
            local_now=in_the_daytime,
        )
        self.addCleanup(self.companion.lock)
        database, _code = self.companion.store.create("Allo", PASSWORD)
        database.close()
        self.profile_id = self.companion.profiles()[0].id
        self.changes = 0

        def changed() -> None:
            self.changes += 1

        self.companion.changed = changed

    def open_on_the_computer(self) -> Book:
        """Return the profile as the desktop opens it (the phone's closed)."""
        self.companion.lock()
        book = Book(
            self.companion.store.unlock(self.profile_id, PASSWORD),
            clock=lambda: TODAY,
            now=lambda: self.now,
            local_now=in_the_daytime,
        )
        self.addCleanup(book.close)
        return book


class CompanionQuestsTests(QuestsTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.companion.unlock(self.profile_id, PASSWORD)
        self.companion.quick_add("Do the dishes")
        self.changes = 0

    def test_coin_is_earned_by_finishing_tasks(self) -> None:
        self.assertEqual(self.companion.coin(), 0)
        task = self.companion.today().daily[0]
        self.companion.complete(task.task_id)
        self.assertEqual(self.companion.coin(), coin_for(task.rarity))
        self.companion.undo(task.task_id)
        self.assertEqual(self.companion.coin(), 0)

    def test_the_phone_and_the_computer_agree_on_the_coin(self) -> None:
        task = self.companion.today().daily[0]
        self.companion.complete(task.task_id)
        earned = self.companion.coin()
        self.assertEqual(self.open_on_the_computer().coin.balance(), earned)

    def test_looking_changes_nothing(self) -> None:
        quests = self.companion.side_quests()
        self.assertEqual(quests.scores.plays(Cabinet.SNAKE), 0)
        self.companion.coin()
        self.assertEqual(self.changes, 0, "nothing to sync")

    def test_nothing_without_an_open_profile(self) -> None:
        self.companion.lock()
        for look in (self.companion.side_quests, self.companion.coin):
            with self.subTest(look.__name__), self.assertRaisesRegex(UserError, "Unlock"):
                look()


class OldTakingsTests(QuestsTestCase):
    def test_takings_collected_before_still_count(self) -> None:
        self.companion.lock()
        database = self.companion.store.unlock(self.profile_id, PASSWORD)
        ledger = LedgerStore(database)  # what an older version's Taproom wrote
        ledger.add(GAME, FOUND, self.now)
        ledger.add(GAME, COLLECT, self.now + timedelta(hours=3), {"rate": 2.0, "hours": 8})
        database.close()
        self.companion.unlock(self.profile_id, PASSWORD)
        self.assertEqual(self.companion.coin(), 6)


@unittest.skipIf(ft is None, "Flet isn't installed")
class SideQuestsScreenTests(QuestsTestCase):
    def setUp(self) -> None:
        super().setUp()
        from numbergoup.ui_mobile.views.quests_view import SideQuestsScreen

        self.companion.unlock(self.profile_id, PASSWORD)
        self.host = FakeHost(self.companion)
        self.screen = SideQuestsScreen(self.host)
        self.screen.refresh()

    def test_every_game_with_what_its_about(self) -> None:
        from numbergoup.ui_mobile.views.quests_view import SUBTITLE, TITLE

        shown = texts(self.screen.control)
        self.assertEqual(shown[:2], [TITLE, SUBTITLE])
        for cabinet in Cabinet:
            with self.subTest(cabinet):
                self.assertIn(cabinet.blurb, shown)
        self.host.page.update.assert_called()

    def test_the_taproom_is_gone(self) -> None:
        shown = " ".join(texts(self.screen.control))
        for word in ("Taproom", "takings", "Collect", "waiting"):
            self.assertNotIn(word, shown)

    def test_play_opens_a_game(self) -> None:
        plays = [n for n in walk(self.screen.control) if isinstance(n, ft.FilledButton)]
        self.assertEqual(len(plays), len(Cabinet))
        fire(plays[-1].on_click)
        self.assertEqual(self.host.shown[-1], ("game", list(Cabinet)[-1].key))


if __name__ == "__main__":
    unittest.main()
