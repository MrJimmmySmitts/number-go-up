"""Tests for coin: what tasks pay, what the old Taproom left, the service and syncing."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.coin import coin_for, task_coin
from numbergoup.games.ledger import Entry
from numbergoup.games.taproom import CAP_HOURS, COLLECT, FOUND, GAME, UPGRADE, taproom_coin
from numbergoup.games.taproom import takings as takings_between
from numbergoup.service.book import Book
from numbergoup.storage.database import Database
from numbergoup.storage.ledger import LedgerStore

START = datetime(2026, 12, 3, 8, 0, tzinfo=UTC)


def entry(action: str, hours: float, uid: str = "", **data: object) -> Entry:
    return Entry(GAME, action, START + timedelta(hours=hours), dict(data), uid)


class CoinTests(unittest.TestCase):
    def test_each_rarity_pays(self) -> None:
        self.assertEqual([coin_for(r) for r in Rarity], [1, 3, 6, 15, 40])
        self.assertEqual(task_coin({Rarity.COMMON: 5, Rarity.EPIC: 1}), 20)

    def test_games_are_found_by_their_key(self) -> None:
        self.assertIs(Cabinet.from_key("snake"), Cabinet.SNAKE)
        self.assertIsNone(Cabinet.from_key("garden"))


class OldTaproomTests(unittest.TestCase):
    def test_takings_filled_at_the_rate_up_to_the_cap(self) -> None:
        self.assertEqual(takings_between(START, START + timedelta(hours=2), 3.0), 6)
        later = START + timedelta(days=3)
        self.assertEqual(takings_between(START, later, 3.0), int(CAP_HOURS * 3.0))
        self.assertEqual(takings_between(START, START - timedelta(hours=1), 3.0), 0)

    def test_what_the_entries_add(self) -> None:
        coin = taproom_coin(
            [
                entry(FOUND, 1),
                entry(FOUND, 0),  # another device founded it first: the earliest counts
                entry(COLLECT, 3, rate=2.0),  # three hours at 2 an hour
                entry("buy", 4, room="garden", price=40),  # rooms: refunded long ago
                entry(UPGRADE, 4, upgrade="sign", price=150),  # withdrawn: refunded
                entry(UPGRADE, 4, upgrade="barrels", price=60),
                entry(UPGRADE, 5, upgrade="barrels", price=60),  # bought twice: once counts
                Entry("arcade", COLLECT, START, {"rate": 99.0}),  # another game's
            ]
        )
        self.assertEqual(coin, 6 - 60)

    def test_two_devices_collecting_the_same_hours_are_paid_once(self) -> None:
        first = entry(COLLECT, 4, "a", rate=2.0)
        second = entry(COLLECT, 4 + 1 / 60, "b", rate=2.0)
        self.assertEqual(taproom_coin([entry(FOUND, 0), second, first]), 8)

    def test_damaged_entries_add_nothing(self) -> None:
        coin = taproom_coin(
            [
                entry(COLLECT, 3, rate=2.0),  # never founded: nothing to count from
                entry(FOUND, 4),
                entry(COLLECT, 6, rate="lots"),
                entry(COLLECT, 8, rate=-5.0),
                entry(UPGRADE, 9, upgrade="taps", price="free"),
                entry(UPGRADE, 9, upgrade=["cellar"], price=10),
            ]
        )
        self.assertEqual(coin, 0)


class ServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.database = Database(Path(self._dir.name) / "a.db")
        self.book = Book(self.database, now=lambda: START)

    def tearDown(self) -> None:
        self.book.close()
        self._dir.cleanup()

    def earn(self, book: Book, title: str) -> int:
        task = book.tasks.add(title, Rarity.LEGENDARY, (Skill.STRENGTH,))
        book.tasks.log(task.id)
        return task.id

    def test_tasks_pay_coin_and_undoing_takes_it_back(self) -> None:
        self.assertEqual(self.book.coin.balance(), 0)
        task_id = self.earn(self.book, "Swim across the bay")
        self.assertEqual(self.book.coin.balance(), 40)
        self.book.tasks.undo_log(task_id)
        self.assertEqual(self.book.coin.balance(), 0)

    def test_looking_writes_nothing(self) -> None:
        before = self.book.changes_since()
        self.book.coin.balance()
        self.assertEqual(self.book.changes_since(), before)

    def test_an_old_taprooms_coin_counts_and_syncs(self) -> None:
        self.earn(self.book, "Swim across the bay")
        ledger = LedgerStore(self.database)
        ledger.add(GAME, FOUND, START)
        ledger.add(GAME, COLLECT, START + timedelta(hours=3), {"rate": 2.0, "hours": 8})
        ledger.add(GAME, UPGRADE, START + timedelta(hours=4), {"upgrade": "taps", "price": 30})
        self.assertEqual(self.book.coin.balance(), 40 + 6 - 30)
        phone = Book(Database(Path(self._dir.name) / "b.db"), now=lambda: START)
        try:
            phone.merge(self.book.changes_since())
            self.assertEqual(phone.coin.balance(), self.book.coin.balance())
        finally:
            phone.close()


if __name__ == "__main__":
    unittest.main()
