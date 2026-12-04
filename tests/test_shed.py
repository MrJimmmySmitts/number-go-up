"""Tests for the Garden Shed: a pot, the shed worked out from the ledger, and its service."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.domain.errors import UserError
from numbergoup.games.ledger import Entry
from numbergoup.games.shed.crops import Crop, Nutrient
from numbergoup.games.shed.pot import BUGS_AFTER, STOPS_AT, WATER_HOURS, WEEDS_AFTER, Pot
from numbergoup.games.shed.shed import (
    FEED,
    GAME,
    HARVEST,
    PLANT,
    SEEDS_BACK,
    SOIL,
    SPRAY,
    START_SEEDS,
    STATIONS,
    WATER,
    WEED,
    Act,
    Shed,
    build,
)
from numbergoup.service.book import Book
from numbergoup.service.hub import TOPIC_SHED
from numbergoup.storage.database import Database

START = datetime(2026, 12, 5, 8, 0, tzinfo=UTC)
N, P, K = Nutrient.NITROGEN, Nutrient.PHOSPHORUS, Nutrient.POTASSIUM


def entry(action: str, hours: float, station: int = 0, **data: str) -> Entry:
    at = START + timedelta(hours=hours)
    return Entry(GAME, action, at, {"station": station, **data}, uid=f"{action}{hours}{station}")


def potted(crop: Crop = Crop.LETTUCE) -> Pot:
    pot = Pot()
    pot.fill(0.0, 100.0)
    pot.plant(crop, 0.0, 100.0)
    pot.give_water()
    return pot


def wait(pot: Pot, hours: float, start: float = 0.0) -> None:
    for step in range(round(hours * 12)):
        pot.wait(start + step / 12, 1 / 12)


class PotTests(unittest.TestCase):
    def test_fresh_soil_is_rich_and_a_healthy_plant_ripens_on_time(self) -> None:
        pot = potted(Crop.LETTUCE)
        self.assertEqual(pot.nutrients, dict.fromkeys(Nutrient, 1.0))
        self.assertEqual(pot.health(), 1.0)
        wait(pot, Crop.LETTUCE.hours - 0.5)
        self.assertFalse(pot.ripe)
        wait(pot, 0.5, Crop.LETTUCE.hours - 0.5)
        self.assertTrue(pot.ripe)

    def test_a_crop_uses_most_of_its_hungriest_nutrient(self) -> None:
        pot = potted(Crop.CARROT)
        self.assertIs(Crop.CARROT.hungriest, P)
        for hour in range(int(Crop.CARROT.hours) + 1):
            pot.give_water()
            wait(pot, 1, hour)
        self.assertTrue(pot.ripe)
        self.assertAlmostEqual(pot.nutrients[P], 1 - Crop.CARROT.uses[P])
        self.assertGreater(pot.nutrients[N], pot.nutrients[P])

    def test_a_dry_plant_slows_to_a_stop_but_never_dies(self) -> None:
        pot = potted(Crop.TOMATO)
        wait(pot, WATER_HOURS + 1)
        self.assertEqual(pot.water, 0.0)
        self.assertEqual(pot.speed(), 0.0)
        self.assertEqual(pot.needs()[0], "water")
        stuck = pot.growth
        wait(pot, 48, WATER_HOURS + 1)
        self.assertEqual(pot.growth, stuck, "it waits")
        self.assertEqual(pot.crop, Crop.TOMATO, "still there")
        pot.give_water()
        wait(pot, 1, 100)
        self.assertGreater(pot.growth, stuck, "and grows again at once")

    def test_health_is_the_weakest_factor_and_sets_the_speed(self) -> None:
        pot = potted()
        pot.nutrients[N] = 0.1
        self.assertAlmostEqual(pot.health(), 0.5)
        self.assertEqual(pot.needs(), ["nitrogen"])
        self.assertAlmostEqual(pot.speed(), (0.5 - STOPS_AT) / (1 - STOPS_AT))
        pot.feed(N)
        self.assertAlmostEqual(pot.nutrients[N], 0.6)
        pot.bugs = 1.0
        self.assertAlmostEqual(pot.health(), 0.3)
        self.assertEqual(pot.speed(), 0.0)

    def test_weeds_and_bugs_come_when_due_and_fill_up(self) -> None:
        pot = Pot()
        pot.fill(0.0, 2.0)
        pot.plant(Crop.LETTUCE, 0.0, 3.0)
        wait(pot, 2)
        self.assertEqual((pot.weeds, pot.bugs), (0.0, 0.0))
        wait(pot, 2, 2)
        self.assertGreater(pot.weeds, pot.bugs)
        self.assertGreater(pot.bugs, 0)
        wait(pot, 24, 4)
        self.assertEqual((pot.weeds, pot.bugs), (1.0, 1.0))
        self.assertTrue(pot.settled, "a neglected pot stops changing")
        pot.pull_weeds(28, 5)
        pot.spray(28)
        self.assertEqual((pot.weeds, pot.bugs), (0.0, 0.0))
        self.assertEqual(pot.bugs_due, 28 + 6)

    def test_harvest_keeps_the_used_soil(self) -> None:
        pot = potted()
        self.assertIsNone(pot.harvest(), "not ripe yet")
        pot.growth = 1.0
        pot.nutrients[N] = 0.2
        self.assertIs(pot.harvest(), Crop.LETTUCE)
        self.assertIsNone(pot.crop)
        self.assertTrue(pot.soil)
        self.assertEqual(pot.nutrients[N], 0.2)


class ShedTests(unittest.TestCase):
    def test_it_starts_with_empty_pots_and_a_packet_of_seeds(self) -> None:
        shed = build([], START)
        self.assertEqual(len(shed.pots), STATIONS)
        self.assertFalse(any(pot.soil for pot in shed.pots))
        self.assertEqual(shed.seeds, dict.fromkeys(Crop, START_SEEDS))
        self.assertEqual(shed.total_harvested, 0)

    def test_planting_pots_the_seed_in_fresh_soil(self) -> None:
        shed = build([entry(PLANT, 0, 3, crop="carrot")], START)
        pot = shed.pots[3]
        self.assertTrue(pot.soil)
        self.assertIs(pot.crop, Crop.CARROT)
        self.assertEqual(shed.seeds[Crop.CARROT], START_SEEDS - 1)
        self.assertTrue(WEEDS_AFTER[0] <= pot.weeds_due - shed.clock <= WEEDS_AFTER[1])
        self.assertTrue(BUGS_AFTER[0] <= pot.bugs_due - shed.clock <= BUGS_AFTER[1])

    def test_a_whole_crop_from_seed_to_harvest(self) -> None:
        entries = [entry(PLANT, 0, crop="lettuce"), entry(WATER, 0)]
        entries += [entry(WATER, h) for h in (2, 4)]
        entries.append(entry(HARVEST, 4.5))
        shed = build(entries, START + timedelta(hours=5))
        self.assertEqual(shed.harvested[Crop.LETTUCE], 1)
        self.assertEqual(shed.seeds[Crop.LETTUCE], START_SEEDS - 1 + SEEDS_BACK)
        self.assertIsNone(shed.pots[0].crop)

    def test_what_cant_be_done_is_refused_and_ignored(self) -> None:
        shed = build([entry(PLANT, 0, crop="lettuce")], START)
        cases = {
            Act(PLANT, 0, Crop.TOMATO): "already growing",
            Act(PLANT, 1): "Pick a packet",
            Act(WATER, 1): "nothing planted",
            Act(FEED, 1, nutrient=N): "no soil",
            Act(FEED, 0, nutrient=N): "plenty of nitrogen",
            Act(WEED, 0): "no weeds",
            Act(SPRAY, 2): "no plant",
            Act(HARVEST, 0): "isn't ready yet (0% grown)",
            Act(SOIL, 0): "Harvest the plant",
            Act(WATER, 9): "no stand",
        }
        for act, words in cases.items():
            reason = shed.why_not(act)
            self.assertIsNotNone(reason, act)
            self.assertIn(words, reason or "")
        self.assertIsNone(shed.why_not(Act(WATER, 0)))
        out = [entry(PLANT, h, h, crop="tomato") for h in range(START_SEEDS + 1)]
        shed = build(out, START + timedelta(hours=5))
        self.assertEqual(shed.seeds[Crop.TOMATO], 0)
        self.assertIsNone(shed.pots[START_SEEDS].crop, "no seed left for the third")
        self.assertIn("no tomato seeds", shed.why_not(Act(PLANT, 5, Crop.TOMATO)) or "")

    def test_bad_entries_are_skipped(self) -> None:
        odd = [
            Entry(GAME, "dance", START, {"station": 0}),
            Entry(GAME, PLANT, START, {"station": "x", "crop": "lettuce"}),
            Entry(GAME, PLANT, START, {"station": 0, "crop": "pumpkin"}),
        ]
        shed = build(odd, START)
        self.assertEqual(shed.growing, 0)

    def test_pests_spread_to_the_stands_either_side(self) -> None:
        crops = {2: "lettuce", 3: "carrot", 4: "tomato"}
        entries = [entry(PLANT, 0, s, crop=crop) for s, crop in crops.items()]
        later = START + timedelta(hours=30)
        shed = build(entries, later)
        self.assertEqual([shed.pots[s].weeds for s in (2, 3, 4)], [1.0, 1.0, 1.0])
        self.assertEqual(shed.pots[5].weeds, 0.0, "no soil there")
        lone = Shed()
        lone.wait(0)
        lone.pots[3].fill(0, 1.0)
        lone.pots[4].fill(0, 1000.0)
        lone.wait(6)
        self.assertGreater(lone.pots[4].weeds, 0, "caught from its neighbour long before its own")

    def test_every_device_works_out_the_same_shed(self) -> None:
        entries = [entry(PLANT, 0, s, crop="tomato") for s in (0, 6)]
        entries.append(entry(WATER, 1, 0))
        one = build(entries, START + timedelta(hours=9))
        two = build(list(reversed(entries)), START + timedelta(hours=9))
        self.assertEqual(one.pots, two.pots)


class ShedServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.now = START
        self.book = self.open("a.db")
        self.topics: list[str] = []
        self.book.subscribe(self.topics.append)

    def open(self, name: str) -> Book:
        book = Book(Database(Path(self._dir.name) / name), now=lambda: self.now)
        self.addCleanup(book.close)
        return book

    def test_tending_is_noted_and_the_shed_moves_on_with_time(self) -> None:
        shed = self.book.shed
        shed.act(Act(PLANT, 0, Crop.LETTUCE))
        shed.act(Act(WATER, 0))
        self.assertEqual(self.topics, [TOPIC_SHED] * 2)
        with self.assertRaisesRegex(UserError, "already well watered"):
            shed.act(Act(WATER, 0))
        self.assertEqual(len(self.topics), 2, "a refusal changes nothing")
        self.now += timedelta(hours=2)
        self.assertAlmostEqual(shed.state().pots[0].growth, 0.5)
        self.now += timedelta(hours=3)
        shed.act(Act(WATER, 0))
        self.now += timedelta(hours=3)
        shed.act(Act(HARVEST, 0))
        self.assertEqual(shed.state().total_harvested, 1)
        self.assertEqual(shed.rebuilds, 1, "moved on, not worked out again each time")

    def test_the_shed_syncs(self) -> None:
        self.book.shed.act(Act(PLANT, 2, Crop.TOMATO))
        phone = self.open("b.db")
        self.now += timedelta(hours=1)  # the phone looks later, then hears of the planting
        self.assertIsNone(phone.shed.state().pots[2].crop)
        phone.merge(self.book.changes_since())
        self.assertIs(phone.shed.state().pots[2].crop, Crop.TOMATO)
        self.assertEqual(phone.shed.rebuilds, 2, "an older entry means starting again")


if __name__ == "__main__":
    unittest.main()
