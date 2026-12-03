"""Tests for coin and the Taproom: the rules, the service, and syncing the ledger."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.domain.errors import UserError
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.games.coin import coin_for, task_coin
from numbergoup.games.ledger import Entry
from numbergoup.games.taproom import (
    BUY,
    CAP_HOURS,
    COLLECT,
    FOUND,
    GAME,
    Room,
    Tier,
    build,
    hearth_level_for_space,
    room_space,
    takings,
    takings_rate,
    tier_for,
    why_not_buy,
)
from numbergoup.service.book import Book
from numbergoup.service.hub import TOPIC_TAPROOM
from numbergoup.storage.database import Database

START = datetime(2026, 12, 3, 8, 0, tzinfo=UTC)


def entry(action: str, hours: float, uid: str = "", **data: object) -> Entry:
    return Entry(GAME, action, START + timedelta(hours=hours), dict(data), uid)


class CoinTests(unittest.TestCase):
    def test_each_rarity_pays(self) -> None:
        self.assertEqual([coin_for(r) for r in Rarity], [1, 3, 6, 15, 40])
        self.assertEqual(task_coin({Rarity.COMMON: 5, Rarity.EPIC: 1}), 20)


class RuleTests(unittest.TestCase):
    def test_tiers_follow_the_character_level(self) -> None:
        self.assertIs(tier_for(1), Tier.SHACK)
        self.assertIs(tier_for(5), Tier.INN)
        self.assertIs(tier_for(30), Tier.HALL)
        self.assertIs(Tier.SHACK.next, Tier.INN)
        self.assertIsNone(Tier.HALL.next)

    def test_hearth_makes_space_for_rooms(self) -> None:
        self.assertEqual([room_space(level) for level in (1, 3, 4, 8, 16, 99)], [1, 1, 2, 3, 5, 5])
        self.assertEqual(hearth_level_for_space(2), 4)
        self.assertEqual(room_space(hearth_level_for_space(3)), 3)

    def test_takings_fill_at_the_rate_up_to_the_cap(self) -> None:
        rate = takings_rate(1, Tier.INN)
        self.assertEqual(rate, 4.5)
        self.assertEqual(takings(START, START + timedelta(hours=2), rate), 9)
        self.assertEqual(takings(START, START + timedelta(days=3), rate), int(CAP_HOURS * rate))
        self.assertEqual(takings(START, START - timedelta(hours=1), rate), 0, "clock went back")

    def test_building_the_taproom_from_its_entries(self) -> None:
        taproom = build(
            [
                entry(FOUND, 1),
                entry(FOUND, 0),  # another device founded it first: the earliest counts
                entry(COLLECT, 3, rate=2.0),
                entry(BUY, 4, room="garden", price=40),
                entry(BUY, 5, room="garden", price=40),  # bought twice before syncing
                entry(BUY, 6, room="nowhere", price=5),
            ]
        )
        self.assertEqual(taproom.founded, START)
        self.assertEqual(list(taproom.rooms), [Room.GARDEN])
        self.assertEqual(taproom.spent, 40, "a room is paid for once")
        self.assertEqual(taproom.collected, 6)
        self.assertEqual(taproom.waiting(START + timedelta(hours=5), 3.0), 6)
        self.assertEqual(taproom.full_at(), START + timedelta(hours=3 + CAP_HOURS))

    def test_two_devices_collecting_the_same_hours_are_paid_once(self) -> None:
        first = entry(COLLECT, 4, "a", rate=2.0)
        second = entry(COLLECT, 4 + 1 / 60, "b", rate=2.0)
        taproom = build([entry(FOUND, 0), second, first])
        self.assertEqual(taproom.collected, 8, "four hours, then one minute (0 coin)")

    def test_why_a_room_cant_be_built(self) -> None:
        empty = build([entry(FOUND, 0)])
        self.assertIsNone(why_not_buy(empty, Room.GARDEN, 40, 1))
        self.assertIn("costs 40 coin; you have 39", why_not_buy(empty, Room.GARDEN, 39, 1) or "")
        garden = build([entry(FOUND, 0), entry(BUY, 1, room="garden", price=40)])
        self.assertIn("already built", why_not_buy(garden, Room.GARDEN, 999, 9) or "")
        self.assertIn("Hearth level 4", why_not_buy(garden, Room.FORGE, 999, 3) or "")
        self.assertIsNone(why_not_buy(garden, Room.FORGE, 999, 4))


class ServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.now = START
        self.book = self.open("a.db")
        self.topics: list[str] = []
        self.book.subscribe(self.topics.append)

    def tearDown(self) -> None:
        self.book.close()
        self._dir.cleanup()

    def open(self, name: str) -> Book:
        return Book(Database(Path(self._dir.name) / name), now=lambda: self.now)

    def earn(self, book: Book, title: str, rarity: Rarity = Rarity.LEGENDARY) -> int:
        task = book.tasks.add(title, rarity, (Skill.MIGHT,))
        book.tasks.log(task.id)
        return task.id

    def test_tasks_pay_coin_and_undoing_takes_it_back(self) -> None:
        self.assertEqual(self.book.taproom.coin(), 0)
        task_id = self.earn(self.book, "Swim across the bay")
        self.assertEqual(self.book.taproom.coin(), 40)
        self.book.tasks.undo_log(task_id)
        self.assertEqual(self.book.taproom.coin(), 0)

    def test_takings_fill_and_are_collected(self) -> None:
        state = self.book.taproom.state()  # the Taproom opens now
        self.assertEqual((state.waiting, state.tier, state.rate), (0, Tier.SHACK, 2.0))
        self.assertEqual(self.book.taproom.collect(), 0, "nothing yet")
        self.now += timedelta(hours=3, minutes=30)
        state = self.book.taproom.state()
        self.assertEqual(state.waiting, 7)
        self.assertEqual(state.full_in, timedelta(hours=4, minutes=30))
        self.assertEqual(self.book.taproom.collect(), 7)
        self.assertEqual(self.topics, [TOPIC_TAPROOM])
        self.assertEqual(self.book.taproom.state().waiting, 0)
        self.assertEqual(self.book.taproom.coin(), 7)
        self.now += timedelta(days=2)
        self.assertEqual(self.book.taproom.state().fraction, 1.0, "full, and waiting")

    def test_building_a_room(self) -> None:
        with self.assertRaisesRegex(UserError, "costs 40 coin"):
            self.book.taproom.buy(Room.GARDEN)
        self.earn(self.book, "Swim across the bay")
        self.book.taproom.buy(Room.GARDEN)
        state = self.book.taproom.state()
        self.assertEqual(state.coin, 0)
        self.assertEqual(state.rate, 3.0, "a room adds to the takings")
        self.assertEqual([s.room for s in state.rooms if s.built], [Room.GARDEN])
        forge = next(s for s in state.rooms if s.room is Room.FORGE)
        self.assertIn("Hearth level 4", forge.reason or "")
        with self.assertRaises(UserError):
            self.book.taproom.buy(Room.FORGE)

    def test_the_ledger_syncs_and_both_devices_agree(self) -> None:
        phone = self.open("b.db")
        try:
            self.earn(self.book, "Swim across the bay")
            self.book.taproom.state()
            self.now += timedelta(hours=2)
            self.book.taproom.collect()
            self.book.taproom.buy(Room.GARDEN)
            phone.merge(self.book.changes_since())
            self.assertEqual(phone.taproom.coin(), self.book.taproom.coin())
            built = [s.room for s in phone.taproom.state().rooms if s.built]
            self.assertEqual(built, [Room.GARDEN])
            self.now += timedelta(hours=1)
            self.assertEqual(phone.taproom.state().waiting, self.book.taproom.state().waiting)
        finally:
            phone.close()


if __name__ == "__main__":
    unittest.main()
