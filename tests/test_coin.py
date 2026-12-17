"""Tests for coin: what tasks pay, what the old Taproom left, the service and syncing."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.coin import (
    CRITICAL_ODDS,
    STREAK_COIN_FROM,
    Done,
    coin_for,
    is_critical,
    paid,
    task_coin,
    with_streak,
)
from numbergoup.games.ledger import Entry
from numbergoup.games.taproom import CAP_HOURS, COLLECT, FOUND, GAME, UPGRADE, taproom_coin
from numbergoup.games.taproom import takings as takings_between
from numbergoup.service.book import Book
from numbergoup.storage.database import Database
from numbergoup.storage.ledger import LedgerStore

START = datetime(2026, 12, 3, 8, 0, tzinfo=UTC)


TITLES = [f"Task number {n}" for n in range(200)]


def entry(action: str, hours: float, uid: str = "", **data: object) -> Entry:
    return Entry(GAME, action, START + timedelta(hours=hours), dict(data), uid)


class CoinTests(unittest.TestCase):
    def test_each_rarity_pays(self) -> None:
        self.assertEqual([coin_for(r) for r in Rarity], [1, 3, 6, 15, 40])
        day = START.date()
        plain = [title for title in TITLES if not is_critical(title, day)]
        done = [Done(Rarity.COMMON, title, day, n) for n, title in enumerate(plain[:5])]
        done.append(Done(Rarity.EPIC, plain[5], day, 5))
        self.assertEqual(task_coin(done), 20)

    def test_a_critical_pays_double_and_is_the_same_everywhere(self) -> None:
        day = START.date()
        lucky = next(title for title in TITLES if is_critical(title, day))
        self.assertTrue(is_critical(f"  {lucky.upper()} ", day), "the same task, however typed")
        self.assertEqual(paid(Rarity.RARE, True), 2 * coin_for(Rarity.RARE))
        self.assertEqual(task_coin([Done(Rarity.RARE, lucky, day, 1)]), 12)

    def test_a_streak_raises_coin_from_its_first_day_on(self) -> None:
        self.assertEqual([with_streak(1, 0), with_streak(1, 10), with_streak(15, 50)], [1, 2, 23])
        plain = "Walk the dogs"
        for start, bonus in ((STREAK_COIN_FROM - timedelta(days=10), 0), (STREAK_COIN_FROM, 1)):
            days = [start + timedelta(days=n) for n in range(3)]
            done = [Done(Rarity.COMMON, plain, day, 1) for day in days]
            base = sum(paid(Rarity.COMMON, is_critical(plain, day)) for day in days)
            self.assertEqual(task_coin(done), base + bonus, "the third day pays +10%")

    def test_streak_coin_starts_on_16_december_2026_and_not_before(self) -> None:
        """Coin earned before the streak bonus came in stays as it was, on every profile."""
        self.assertEqual(STREAK_COIN_FROM, date(2026, 12, 16))
        plain = "Walk the dogs"
        for last, bonus in ((date(2026, 12, 15), 0), (date(2026, 12, 16), 1)):
            days = [last - timedelta(days=n) for n in range(3)]
            done = [Done(Rarity.COMMON, plain, day, 1) for day in days]
            base = sum(paid(Rarity.COMMON, is_critical(plain, day)) for day in days)
            with self.subTest(last=last.isoformat()):
                self.assertEqual(task_coin(done), base + bonus)

    def test_the_same_title_pays_once_a_day(self) -> None:
        day = STREAK_COIN_FROM - timedelta(days=1)
        title = next(title for title in TITLES if not is_critical(title, day))
        copies = [Done(Rarity.EPIC, title, day, 1), Done(Rarity.EPIC, f" {title.upper()}", day, 2)]
        self.assertEqual(task_coin(copies), coin_for(Rarity.EPIC), "a copy of a task pays nothing")

    def test_about_one_in_twenty_is_a_critical(self) -> None:
        days = [START.date() + timedelta(days=n) for n in range(4000)]
        rate = sum(is_critical("Walk the dog", day) for day in days) / len(days)
        self.assertAlmostEqual(rate, 1 / CRITICAL_ODDS, delta=0.015)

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
        self.book = Book(self.database, clock=START.date, now=lambda: START)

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

    def test_a_critical_task_says_so_and_pays_double(self) -> None:
        lucky = next(title for title in TITLES if is_critical(title, START.date()))
        task = self.book.tasks.add(lucky, Rarity.RARE, [Skill.STRENGTH])
        outcome = self.book.tasks.log(task.id)
        self.assertTrue(outcome.critical)
        self.assertEqual(outcome.coin, 2 * coin_for(Rarity.RARE))
        self.assertEqual(self.book.coin.balance(), 2 * coin_for(Rarity.RARE))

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
        phone = Book(Database(Path(self._dir.name) / "b.db"), clock=START.date, now=lambda: START)
        try:
            phone.merge(self.book.changes_since())
            self.assertEqual(phone.coin.balance(), self.book.coin.balance())
        finally:
            phone.close()


if __name__ == "__main__":
    unittest.main()
