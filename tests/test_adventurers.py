"""Tests for the Adventurers' board and the upgrades its trophies buy: rules, service, sync."""

from __future__ import annotations

import os
import random
import sys
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from itertools import count
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.domain.errors import UserError
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.games import taproom
from numbergoup.games.adventurers import (
    BOLD_TROPHIES,
    GAME,
    MOST_LUCK,
    MOST_TRIPS,
    SCENES,
    SURE_TROPHIES,
    TRIP,
    Destination,
    Trip,
    build,
    daily_trips,
    luck,
    why_not_keep,
)
from numbergoup.games.forge import Metal, Quality
from numbergoup.games.ledger import Entry
from numbergoup.games.upgrades import Upgrade, why_not_upgrade
from numbergoup.service.adventurers import NOT_OVER
from numbergoup.service.book import Book
from numbergoup.service.hub import TOPIC_TAPROOM
from numbergoup.storage.database import Database

START = datetime(2026, 12, 3, 8, 0, tzinfo=UTC)
NUMBERS = count()


def at(hours: float) -> datetime:
    return START + timedelta(hours=hours)


def kept(
    hours: float, destination: object = "mill", trophies: object = 2, **extra: object
) -> Entry:
    data = {"destination": destination, "trophies": trophies, "story": ["The party set out."]}
    data.update(extra)
    return Entry(GAME, TRIP, at(hours), data)


def trip_with(destination: Destination, rolls: tuple[float, ...], kinship: int = 0) -> Trip:
    return Trip(destination, SCENES[: destination.stops], rolls, luck(kinship))


class TripTests(unittest.TestCase):
    def test_the_sure_way_always_finds_a_trophy(self) -> None:
        trip = trip_with(Destination.MILL, (0.99, 0.99))
        first = trip.choose(bold=False)
        self.assertIsNotNone(first)
        self.assertEqual((trip.trophies, trip.done), (SURE_TROPHIES, False))
        self.assertIs(trip.scene, SCENES[1])
        trip.choose(bold=False)
        self.assertTrue(trip.done)
        self.assertIsNone(trip.scene)
        self.assertIsNone(trip.choose(bold=True), "the trip is over")
        self.assertEqual(trip.trophies, 2 * SURE_TROPHIES + Destination.MILL.bonus)
        self.assertEqual(trip.story, (SCENES[0].sure_text, SCENES[1].sure_text))

    def test_the_bold_way_pays_double_or_nothing(self) -> None:
        trip = trip_with(Destination.WOOD, (0.1, 0.9, 0.1))
        win = trip.choose(bold=True)
        miss = trip.choose(bold=True)
        trip.choose(bold=True)
        self.assertEqual([win and win.trophies, miss and miss.trophies], [BOLD_TROPHIES, 0])
        self.assertEqual(trip.story[1], SCENES[1].miss_text)
        self.assertEqual(trip.trophies, 2 * BOLD_TROPHIES + Destination.WOOD.bonus)
        self.assertEqual(Destination.WOOD.most, 3 * BOLD_TROPHIES + 1)

    def test_a_trip_draws_different_stops(self) -> None:
        trip = Trip.start(Destination.PEAK, 12, random.Random(4))
        self.assertEqual(len(trip.scenes), Destination.PEAK.stops)
        self.assertEqual(len(set(trip.scenes)), len(trip.scenes), "no stop twice")
        self.assertEqual(len(trip.rolls), len(trip.scenes))
        self.assertAlmostEqual(trip.luck, luck(12))
        self.assertTrue(Trip.start(Destination.MILL, 1).scenes)


class RuleTests(unittest.TestCase):
    def test_kinship_brings_luck_and_trips(self) -> None:
        self.assertEqual([luck(level) for level in (0, 10)], [0.5, 0.8])
        self.assertEqual(luck(99), MOST_LUCK)
        self.assertEqual([daily_trips(level) for level in (0, 4, 9, 99)], [2, 3, 4, MOST_TRIPS])
        self.assertIs(Destination.from_key("crypt"), Destination.CRYPT)
        self.assertIsNone(Destination.from_key("moon"))
        self.assertEqual([d.kinship for d in Destination], sorted(d.kinship for d in Destination))

    def test_trips_from_the_entries(self) -> None:
        board = build(
            [
                kept(1.2, "wood", 3),
                kept(1, "mill", 99),  # more than the mill can give: capped
                kept(1.3, "moon", 5),  # unknown
                kept(1.4, "mill", "lots"),  # not a number: none
                kept(1.5, "mill", 1, story="not a list"),
                kept(1.6, "mill", 1, story=["Fine.", 7]),
                Entry(GAME, "rest", at(1.7), {"destination": "mill"}),
            ]
        )
        self.assertEqual(
            [(j.destination, j.trophies) for j in board.journeys],
            [
                (Destination.MILL, Destination.MILL.most),
                (Destination.WOOD, 3),
                (Destination.MILL, 0),
                (Destination.MILL, 1),
                (Destination.MILL, 1),
            ],
        )
        self.assertEqual(board.trophies_made, Destination.MILL.most + 5)
        self.assertEqual(board.journeys[3].story, ())
        self.assertEqual(board.journeys[4].story, ("Fine.",))
        self.assertEqual(board.chronicle(2)[0].at, at(1.6), "newest first")
        self.assertEqual(board.chronicle(0), ())
        self.assertEqual(board.kept_on(at(1).astimezone().date()), 5)

    def test_why_a_trip_cant_be_kept(self) -> None:
        today = START.astimezone().date()
        board = build([kept(0), kept(0.5)])
        self.assertIn("Kinship level 4", why_not_keep(board, Destination.WOOD, 3, today) or "")
        self.assertIn("practice", why_not_keep(board, Destination.MILL, 1, today) or "")
        self.assertIsNone(why_not_keep(board, Destination.MILL, 4, today), "three a day at 4")
        self.assertIsNone(why_not_keep(board, Destination.MILL, 1, today + timedelta(days=1)))


class UpgradeTests(unittest.TestCase):
    def test_the_new_upgrades_need_trophies(self) -> None:
        wall = Upgrade.TROPHY_WALL
        self.assertEqual((wall.trophies, wall.rate), (4, 3.0))
        self.assertIn("4 trophies", why_not_upgrade(wall, [], 999, 99, trophies=3) or "")
        self.assertIsNone(why_not_upgrade(wall, [], 999, 99, trophies=4))
        self.assertEqual(Upgrade.BARRELS.trophies, 0)
        spent = taproom.build(
            [
                Entry(taproom.GAME, taproom.FOUND, at(0), {}),
                Entry(
                    taproom.GAME, taproom.UPGRADE, at(1), {"upgrade": "trophy_wall", "trophies": 4}
                ),
                Entry(taproom.GAME, taproom.UPGRADE, at(2), {"upgrade": "barrels"}),  # older row
            ]
        )
        self.assertEqual(spent.trophies_spent, 4)


class ServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.now = START
        self.book = self.open("a.db")
        self.addCleanup(self.book.close)

    def open(self, name: str) -> Book:
        return Book(Database(Path(self._dir.name) / name), now=lambda: self.now)

    def earn(self, book: Book, tasks: int, skill: Skill = Skill.KINSHIP) -> None:
        for _ in range(tasks):
            title = f"Call an old friend, number {next(NUMBERS)}"
            task = book.tasks.add(title, Rarity.LEGENDARY, (skill,))
            book.tasks.log(task.id)

    def finished(self, book: Book, destination: Destination = Destination.MILL) -> Trip:
        trip = book.adventurers.new_trip(destination, random.Random(5))
        while not trip.done:
            trip.choose(bold=False)
        return trip

    def test_kinship_opens_destinations(self) -> None:
        state = self.book.adventurers.state()
        kinship = self.book.progress.skills()[Skill.KINSHIP].level
        self.assertEqual(state.kinship_level, kinship)
        self.assertAlmostEqual(state.luck, luck(kinship))
        for item in state.destinations:
            self.assertEqual(item.reason is None, kinship >= item.destination.kinship)
        self.assertIn("Kinship level 12", state.destinations[-1].reason or "")
        with self.assertRaisesRegex(UserError, "Kinship level 12"):
            self.book.adventurers.new_trip(Destination.PEAK)
        self.assertEqual(state.chronicle, ())

    def test_finished_trips_are_kept_up_to_the_daily_limit(self) -> None:
        topics: list[str] = []
        self.book.subscribe(topics.append)
        under_way = self.book.adventurers.new_trip(Destination.MILL, random.Random(1))
        with self.assertRaisesRegex(UserError, NOT_OVER):
            self.book.adventurers.keep(under_way)
        limit = self.book.adventurers.state().daily_trips
        for _ in range(limit):
            self.assertEqual(self.book.adventurers.keep(self.finished(self.book)), 2)
        self.assertEqual(topics, [TOPIC_TAPROOM] * limit)
        state = self.book.adventurers.state()
        self.assertEqual(
            (state.kept_today, state.trophies, state.practice), (limit, 2 * limit, True)
        )
        self.assertEqual(len(state.chronicle), limit)
        self.assertEqual(len(state.chronicle[0].story), Destination.MILL.stops)
        with self.assertRaisesRegex(UserError, "practice"):
            self.book.adventurers.keep(self.finished(self.book))
        self.now += timedelta(days=1)
        self.assertFalse(self.book.adventurers.state().practice, "a new day")
        self.book.adventurers.keep(self.finished(self.book))
        self.assertEqual(self.book.taproom.state().trophies, 2 * limit + 2)

    def test_trophies_buy_the_new_upgrades(self) -> None:
        self.earn(self.book, 8, Skill.MIGHT)
        self.book.forge.keep(Metal.IRON, Quality.MASTERWORK)
        self.book.forge.keep(Metal.IRON, Quality.MASTERWORK)
        self.book.forge.keep(Metal.IRON, Quality.MASTERWORK)  # 9 fittings
        self.book.adventurers.keep(self.finished(self.book))
        with self.assertRaisesRegex(UserError, "4 trophies"):
            self.book.taproom.upgrade(Upgrade.TROPHY_WALL)
        self.book.adventurers.keep(self.finished(self.book))
        before = self.book.taproom.state()
        self.book.taproom.upgrade(Upgrade.TROPHY_WALL)
        after = self.book.taproom.state()
        self.assertEqual((after.trophies, after.fittings), (0, before.fittings - 8))
        self.assertEqual(after.coin, before.coin - Upgrade.TROPHY_WALL.price)
        self.assertAlmostEqual(after.rate, before.rate + 3.0 * after.tier.multiplier)

    def test_the_board_syncs(self) -> None:
        phone = self.open("b.db")
        self.addCleanup(phone.close)
        self.book.adventurers.keep(self.finished(self.book))
        phone.merge(self.book.changes_since())
        self.assertEqual(phone.adventurers.state().trophies, 2)
        phone.adventurers.keep(self.finished(phone))
        self.book.merge(phone.changes_since())
        state = self.book.adventurers.state()
        self.assertEqual((state.kept_today, state.trophies, len(state.chronicle)), (2, 4, 2))


if __name__ == "__main__":
    unittest.main()
