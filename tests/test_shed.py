"""Tests for the Greenhouse in the app: its service over the ledger, and the gardener's level.

The Greenhouse's own rules are tested in its repository (with the app's old
entries as a contract fixture); these test what the app brings: its ledger
entries under ``shed``, syncing, and the character's level as the gardener's.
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

from greenhouse.crops import Crop
from greenhouse.greenhouse import HARVEST, PLANT, WATER, Act

from numbergoup.domain.errors import UserError
from numbergoup.service.book import Book
from numbergoup.service.hub import TOPIC_SHED, Hub
from numbergoup.service.shed import GAME, ShedService
from numbergoup.storage.database import Database
from numbergoup.storage.ledger import LedgerStore

START = datetime(2026, 12, 5, 8, 0, tzinfo=UTC)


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

    def test_tending_is_noted_and_the_greenhouse_moves_on_with_time(self) -> None:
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

    def test_it_is_kept_under_the_garden_sheds_key(self) -> None:
        self.book.shed.act(Act(PLANT, 1, Crop.CARROT))
        database = Database(Path(self._dir.name) / "a.db")
        self.addCleanup(database.close)
        entries = LedgerStore(database).entries(GAME)
        self.assertEqual(GAME, "shed", "gardens grown before the rename carry on")
        planted = [(e.action, e.data) for e in entries]
        self.assertEqual(planted, [(PLANT, {"station": 1, "crop": "carrot"})])

    def test_the_greenhouse_syncs(self) -> None:
        self.book.shed.act(Act(PLANT, 2, Crop.TOMATO))
        phone = self.open("b.db")
        self.now += timedelta(hours=1)  # the phone looks later, then hears of the planting
        self.assertIsNone(phone.shed.state().pots[2].crop)
        phone.merge(self.book.changes_since())
        self.assertIs(phone.shed.state().pots[2].crop, Crop.TOMATO)
        self.assertEqual(phone.shed.rebuilds, 2, "an older entry means starting again")

    def test_a_new_character_is_a_new_gardener(self) -> None:
        self.assertEqual(self.book.shed.level(), self.book.arcade.level())
        with self.assertRaisesRegex(UserError, "Stand 4 opens at gardener level 2"):
            self.book.shed.act(Act(PLANT, 3, Crop.LETTUCE))
        with self.assertRaisesRegex(UserError, "Bean seeds come at gardener level 2"):
            self.book.shed.act(Act(PLANT, 0, Crop.BEAN))
        self.assertEqual(self.topics, [])


class GardenerLevelTests(unittest.TestCase):
    """The character's level opens stands and seeds; what's in use stays open."""

    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        database = Database(Path(folder.name) / "a.db")
        self.addCleanup(database.close)
        self.level = 6
        self.service = ShedService(
            Hub(database, lambda: date(2026, 12, 5)), lambda: self.level, lambda: START
        )

    def test_the_characters_level_opens_more(self) -> None:
        self.service.act(Act(PLANT, 6, Crop.PUMPKIN))
        self.assertEqual(self.service.level(), 6)
        self.level = 1  # (say the level came from another device's data, and went)
        self.service.act(Act(WATER, 6))
        self.assertIs(self.service.state().pots[6].crop, Crop.PUMPKIN, "in use: still open")
        with self.assertRaisesRegex(UserError, "Stand 6 opens at gardener level 4"):
            self.service.act(Act(PLANT, 5, Crop.LETTUCE))


if __name__ == "__main__":
    unittest.main()
