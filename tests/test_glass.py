"""The Hourglass's shards and crystals in the profile: earned, poured, synced and checked."""

from __future__ import annotations

import os
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing

from numbergoup.service.book import Book
from numbergoup.service.glass import FILL, MOST_SHARDS, SHARDS, UNLOCK
from numbergoup.service.vaults import GAME
from numbergoup.storage.database import Database
from numbergoup.storage.ledger import LedgerStore
from numbergoup.sync.changes import changes_since

START = datetime(2026, 12, 22, 9, 0, tzinfo=UTC)


class GlassServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.database = Database(Path(folder.name) / "profile.db")
        self.addCleanup(self.database.close)
        self.minutes = 0
        self.glass = Book(self.database, now=self.now).glass
        self.ledger = LedgerStore(self.database)

    def now(self) -> datetime:
        self.minutes += 1
        return START + timedelta(minutes=self.minutes)

    def add(self, action: str, data: dict[str, Any], minutes: int) -> None:
        """Note an entry as another device's, at ``minutes``."""
        self.ledger.add(GAME, action, START + timedelta(minutes=minutes), data)

    def have(self) -> tuple[int, dict[str, int]]:
        glass = self.glass.glass()
        return glass.shards, glass.filled

    def test_shards_are_earned_and_poured_a_few_at_a_time_and_sync(self) -> None:
        self.assertEqual(self.have(), (0, {}))
        self.assertFalse(self.glass.fill("longer", 5))
        self.glass.earn(25)
        self.glass.earn(3)
        self.assertTrue(self.glass.fill("longer", 4))
        self.assertEqual(self.glass.glass().times("longer"), 0)
        self.assertTrue(self.glass.fill("longer", 1))
        self.assertEqual(self.glass.glass().times("longer"), 1)
        self.assertTrue(self.glass.fill("sight", 500), "no more than there are")
        self.assertEqual(self.have(), (0, {"longer": 5, "sight": 23}))
        self.assertFalse(self.glass.fill("nonsense", 1))
        kinds = {change.kind for change in changes_since(self.database.connection)}
        self.assertIn("ledger", kinds)

    def test_what_two_devices_poured_in_one_crystal_adds_up(self) -> None:
        self.add(SHARDS, {"count": 40}, 0)
        self.add(FILL, {"key": "longer", "count": 5}, 1)
        self.add(FILL, {"key": "longer", "count": 5}, 2)
        glass = self.glass.glass()
        self.assertEqual((glass.shards, glass.times("longer")), (30, 1))
        self.assertEqual([crystal.shards for crystal in glass.crystals("longer")], [5, 5, 0])

    def test_the_same_shards_poured_on_two_devices_go_in_once(self) -> None:
        self.add(SHARDS, {"count": 8}, 0)
        self.add(FILL, {"key": "sight", "count": 5}, 1)
        self.add(FILL, {"key": "longer", "count": 5}, 2)
        self.assertEqual(self.have(), (0, {"sight": 5, "longer": 3}))

    def test_an_unlock_bought_in_the_trial_version_is_a_full_crystal(self) -> None:
        self.add(SHARDS, {"count": 30}, 0)
        self.add(UNLOCK, {"key": "longer", "time": 1, "cost": 5}, 1)
        self.add(UNLOCK, {"key": "longer", "time": 2, "cost": 20}, 2)
        self.assertEqual(self.have(), (5, {"longer": 25}))
        self.assertEqual(self.glass.glass().times("longer"), 2)

    def test_hostile_entries_from_another_device_come_to_nothing(self) -> None:
        for count in (0, -5, MOST_SHARDS + 1, 10**30, "9", 1.5, True, None, [1]):
            self.add(SHARDS, {"count": count}, 0)
        self.add(SHARDS, {}, 0)
        self.assertEqual(self.have(), (0, {}))
        self.add(SHARDS, {"count": 100}, 1)
        for key in ("x'); DROP TABLE ledger; --", 7, ["longer"], None):
            self.add(FILL, {"key": key, "count": 5}, 2)
        for count in (0, -50, MOST_SHARDS + 1, "5", True, None):
            self.add(FILL, {"key": "longer", "count": count}, 2)
            self.add(UNLOCK, {"key": "longer", "cost": count}, 2)
        self.add("other", {"key": "longer", "count": 5}, 2)
        self.assertEqual(self.have(), (100, {}))
        self.add(FILL, {"key": "longer", "count": 500}, 3)
        self.assertEqual(self.have(), (30, {"longer": 70}), "no more than they hold")


if __name__ == "__main__":
    unittest.main()
