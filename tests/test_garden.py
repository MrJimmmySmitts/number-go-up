"""Tests for the Garden: its rules, the service, the kitchen boost and syncing."""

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
from numbergoup.games.garden import (
    GAME,
    HARVEST,
    KITCHEN_CAP,
    MAX_PLOTS,
    PLANT,
    Harvested,
    Seed,
    build,
    grow_time,
    kitchen_bonus,
    plot_count,
    vigour_level_for_plot,
    why_not_harvest,
    why_not_plant,
)
from numbergoup.games.ledger import Entry
from numbergoup.games.taproom import Room
from numbergoup.service.book import Book
from numbergoup.service.garden import NOT_BUILT
from numbergoup.service.hub import TOPIC_TAPROOM
from numbergoup.storage.database import Database

START = datetime(2026, 12, 3, 8, 0, tzinfo=UTC)


def at(hours: float) -> datetime:
    return START + timedelta(hours=hours)


def entry(action: str, hours: float, uid: str = "", **data: object) -> Entry:
    return Entry(GAME, action, at(hours), dict(data), uid)


class RuleTests(unittest.TestCase):
    def test_vigour_opens_plots(self) -> None:
        self.assertEqual([plot_count(v) for v in (1, 2, 3, 4, 20, 99)], [2, 3, 3, 4, 12, 12])
        self.assertEqual([vigour_level_for_plot(p) for p in (0, 1, 2, 3)], [0, 0, 2, 4])
        for plot in range(MAX_PLOTS):
            self.assertGreater(plot_count(vigour_level_for_plot(plot)), plot)

    def test_vigour_makes_things_grow_faster_up_to_twice_as_fast(self) -> None:
        self.assertEqual(grow_time(Seed.MINT, 1), timedelta(hours=3))
        self.assertLess(grow_time(Seed.MINT, 10), grow_time(Seed.MINT, 5))
        self.assertEqual(grow_time(Seed.MOONPETAL, 200), timedelta(hours=12))

    def test_planting_and_harvesting_from_the_entries(self) -> None:
        garden = build(
            [
                entry(PLANT, 0, "a", plot=0, seed="mint"),
                entry(PLANT, 0.5, "b", plot=0, seed="lavender"),  # the plot was taken
                entry(PLANT, 1, plot=1, seed="lavender"),
                entry(HARVEST, 4, plot=0),
                entry(HARVEST, 5, plot=0),  # nothing there any more
                entry(PLANT, 6, plot=99, seed="mint"),  # no such plot
                entry(PLANT, 6, plot=2, seed="nettle"),  # no such seed
            ]
        )
        self.assertEqual(list(garden.growing), [1])
        self.assertIs(garden.growing[1].seed, Seed.LAVENDER)
        self.assertEqual(garden.harvests, (Harvested(Seed.MINT, at(4)),))
        planting = garden.growing[1]
        self.assertEqual(planting.ready_at(1), at(9))
        self.assertAlmostEqual(planting.progress(at(5), 1), 0.5)

    def test_what_can_be_planted_and_harvested(self) -> None:
        garden = build([entry(PLANT, 0, plot=0, seed="mint")])
        self.assertIn("already growing", why_not_plant(garden, 0, Seed.MINT, 1) or "")
        self.assertIn("Vigour level 2", why_not_plant(garden, 2, Seed.MINT, 1) or "")
        self.assertIn("Vigour level 5", why_not_plant(garden, 1, Seed.LAVENDER, 4) or "")
        self.assertIsNone(why_not_plant(garden, 1, Seed.LAVENDER, 5))
        self.assertIn("isn't ready", why_not_harvest(garden, 0, at(2), 1) or "")
        self.assertIsNone(why_not_harvest(garden, 0, at(3), 1))
        self.assertIn("Nothing", why_not_harvest(garden, 1, at(3), 1) or "")

    def test_the_kitchen_stays_stocked_for_a_while_up_to_double(self) -> None:
        harvests = (Harvested(Seed.MINT, at(0)), Harvested(Seed.LAVENDER, at(1)))
        self.assertAlmostEqual(kitchen_bonus(harvests, at(2)), 0.35)
        self.assertAlmostEqual(kitchen_bonus(harvests, at(13)), 0.25, msg="the mint is used up")
        self.assertEqual(kitchen_bonus(harvests, at(30)), 0)
        many = tuple(Harvested(Seed.MOONPETAL, at(0)) for _ in range(5))
        self.assertEqual(kitchen_bonus(many, at(1)), KITCHEN_CAP)


class ServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.now = START
        self.book = self.open("a.db")

    def tearDown(self) -> None:
        self.book.close()
        self._dir.cleanup()

    def open(self, name: str) -> Book:
        return Book(Database(Path(self._dir.name) / name), now=lambda: self.now)

    def build_garden(self, book: Book) -> None:
        task = book.tasks.add("Swim across the bay", Rarity.LEGENDARY, (Skill.MIGHT,))
        book.tasks.log(task.id)
        book.taproom.buy(Room.GARDEN)

    def test_the_garden_needs_its_room(self) -> None:
        self.assertFalse(self.book.garden.state().built)
        with self.assertRaisesRegex(UserError, NOT_BUILT):
            self.book.garden.plant(0, Seed.MINT)
        self.build_garden(self.book)
        self.assertTrue(self.book.garden.state().built)

    def test_plant_grow_harvest_and_stock_the_kitchen(self) -> None:
        self.build_garden(self.book)
        topics: list[str] = []
        self.book.subscribe(topics.append)
        self.book.garden.plant(0, Seed.MINT)
        self.assertEqual(topics, [TOPIC_TAPROOM])
        state = self.book.garden.state()
        self.assertEqual((state.open_plots, state.growing, state.ready), (2, 1, 0))
        self.assertEqual(state.plots[0].ready_in, timedelta(hours=3))
        self.assertIn("Vigour level 5", state.seeds[1].reason or "")
        with self.assertRaisesRegex(UserError, "isn't ready"):
            self.book.garden.harvest(0)

        rate = self.book.taproom.state().rate
        self.now += timedelta(hours=3)
        self.assertEqual(self.book.garden.state().ready, 1)
        self.assertIs(self.book.garden.harvest(0), Seed.MINT)
        self.assertAlmostEqual(self.book.garden.state().kitchen_bonus, 0.10)
        taproom = self.book.taproom.state()
        self.assertAlmostEqual(taproom.rate, rate * 1.10)
        self.assertAlmostEqual(taproom.kitchen_bonus, 0.10)

    def test_harvest_all(self) -> None:
        self.build_garden(self.book)
        self.book.garden.plant(0, Seed.MINT)
        self.book.garden.plant(1, Seed.MINT)
        self.assertEqual(self.book.garden.harvest_all(), [])
        self.now += timedelta(hours=4)
        self.assertEqual(self.book.garden.harvest_all(), [Seed.MINT, Seed.MINT])
        self.assertAlmostEqual(self.book.garden.state().kitchen_bonus, 0.20)
        self.assertEqual(self.book.garden.state().growing, 0)

    def test_the_garden_syncs(self) -> None:
        phone = self.open("b.db")
        try:
            self.build_garden(self.book)
            self.book.garden.plant(1, Seed.MINT)
            phone.merge(self.book.changes_since())
            state = phone.garden.state()
            self.assertTrue(state.built)
            self.assertIs(state.plots[1].seed, Seed.MINT)
            self.now += timedelta(hours=3)
            phone.garden.harvest(1)
            self.book.merge(phone.changes_since())
            self.assertEqual(self.book.garden.state().growing, 0)
            self.assertAlmostEqual(self.book.garden.state().kitchen_bonus, 0.10)
        finally:
            phone.close()


if __name__ == "__main__":
    unittest.main()
