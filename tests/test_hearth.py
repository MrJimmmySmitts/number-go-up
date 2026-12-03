"""Tests for the hearth fire and the upgrades its warmth buys: rules, service and syncing."""

from __future__ import annotations

import os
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
from numbergoup.games.hearth import (
    GAME,
    MOST_BURN_HOURS,
    MOST_RATE,
    STOKE,
    Hearth,
    build,
    burn_hours,
    warmth_rate,
)
from numbergoup.games.ledger import Entry
from numbergoup.games.upgrades import Upgrade, why_not_upgrade
from numbergoup.service.book import Book
from numbergoup.service.hub import TOPIC_TAPROOM
from numbergoup.storage.database import Database

START = datetime(2026, 12, 3, 8, 0, tzinfo=UTC)
NUMBERS = count()


def at(hours: float) -> datetime:
    return START + timedelta(hours=hours)


def stoke(hours: float, burns: object = 4, rate: object = 1.0, uid: str = "") -> Entry:
    return Entry(GAME, STOKE, at(hours), {"hours": burns, "rate": rate}, uid)


class RuleTests(unittest.TestCase):
    def test_hearth_level_makes_the_fire_longer_and_warmer(self) -> None:
        self.assertEqual(
            [burn_hours(level) for level in (0, 3, 9, 99)], [4, 5, 7, MOST_BURN_HOURS]
        )
        self.assertEqual([warmth_rate(level) for level in (0, 10)], [1.0, 2.0])
        self.assertEqual(warmth_rate(99), MOST_RATE)

    def test_no_stokes_no_fire(self) -> None:
        hearth = Hearth()
        self.assertIsNone(hearth.last)
        self.assertFalse(hearth.burning(START))
        self.assertEqual((hearth.left(START), hearth.warmth_made(at(10))), (timedelta(0), 0))

    def test_a_fire_burns_down_making_warmth(self) -> None:
        hearth = build([stoke(0, 4, 2.0)])
        self.assertTrue(hearth.burning(at(1)))
        self.assertEqual(hearth.left(at(1)), timedelta(hours=3))
        self.assertEqual(hearth.warmth_made(at(1.5)), 3)
        self.assertFalse(hearth.burning(at(4)), "out after its hours")
        self.assertEqual(hearth.warmth_made(at(30)), 8, "nothing more once it's out")
        self.assertEqual(hearth.left(at(30)), timedelta(0))
        self.assertFalse(hearth.burning(at(-1)), "not lit before it was stoked")

    def test_stoking_again_starts_a_fresh_burn(self) -> None:
        hearth = build(
            [
                stoke(3, 4, 1.0, "b"),  # topped up after 3 hours: the first burn stops there
                stoke(0, 4, 1.0, "a"),
                stoke(20, 4, 1.0, "c"),  # long after both had gone out
                Entry(GAME, "poke", at(21), {}),  # unknown
                Entry("garden", STOKE, at(21), {"hours": 4, "rate": 1.0}),  # another game
            ]
        )
        self.assertEqual(len(hearth.stokes), 3)
        self.assertEqual(hearth.warmth_made(at(22)), 3 + 4 + 2)
        self.assertEqual(hearth.left(at(22)), timedelta(hours=2))

    def test_strange_rows_count_for_nothing(self) -> None:
        hearth = build([stoke(0, "long", -1), stoke(1, 999, 999)])
        self.assertEqual((hearth.stokes[0].hours, hearth.stokes[0].rate), (0.0, 0.0))
        self.assertEqual((hearth.stokes[1].hours, hearth.stokes[1].rate), (12, 3.0))


class UpgradeTests(unittest.TestCase):
    def test_the_cosy_upgrades_need_warmth(self) -> None:
        rugs = Upgrade.RUGS
        self.assertEqual((rugs.warmth, rugs.rate), (12, 2.0))
        self.assertIn("12 warmth", why_not_upgrade(rugs, [], 999, 99, warmth=11) or "")
        self.assertIsNone(why_not_upgrade(rugs, [], 999, 99, warmth=12))
        self.assertEqual(Upgrade.BARRELS.warmth, 0)
        built = taproom.build(
            [
                Entry(taproom.GAME, taproom.FOUND, at(0), {}),
                Entry(taproom.GAME, taproom.UPGRADE, at(1), {"upgrade": "rugs", "warmth": 12}),
                Entry(taproom.GAME, taproom.UPGRADE, at(2), {"upgrade": "barrels"}),  # older row
            ]
        )
        self.assertEqual(built.warmth_spent, 12)
        self.assertEqual(taproom.Room.HEARTH.stat, Skill.HEARTH)


class ServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.now = START
        self.book = self.open("a.db")
        self.addCleanup(self.book.close)

    def open(self, name: str) -> Book:
        return Book(Database(Path(self._dir.name) / name), now=lambda: self.now)

    def earn(self, tasks: int) -> None:
        for _ in range(tasks):
            title = f"Tidy the kitchen, round {next(NUMBERS)}"
            task = self.book.tasks.add(title, Rarity.LEGENDARY, (Skill.HEARTH,))
            self.book.tasks.log(task.id)

    def test_stoking_lights_the_fire_and_warmth_builds(self) -> None:
        state = self.book.hearth.state()
        level = self.book.progress.skills()[Skill.HEARTH].level
        self.assertEqual((state.hearth_level, state.burning, state.fraction), (level, False, 0.0))
        self.assertEqual((state.burn_hours, state.rate), (burn_hours(level), warmth_rate(level)))
        topics: list[str] = []
        self.book.subscribe(topics.append)
        self.assertEqual(self.book.hearth.stoke(), timedelta(hours=burn_hours(level)))
        self.assertEqual(topics, [TOPIC_TAPROOM])
        state = self.book.hearth.state()
        self.assertTrue(state.burning)
        self.assertEqual(state.fraction, 1.0)
        self.now += timedelta(hours=2)
        state = self.book.hearth.state()
        self.assertAlmostEqual(state.fraction, 1 - 2 / burn_hours(level))
        self.assertEqual(state.warmth, int(2 * warmth_rate(level)))
        self.now += timedelta(days=1)
        state = self.book.hearth.state()
        self.assertFalse(state.burning)
        self.assertEqual(state.warmth, int(burn_hours(level) * warmth_rate(level)))
        self.assertEqual(self.book.taproom.state().warmth, state.warmth)

    def test_warmth_buys_the_cosy_upgrades(self) -> None:
        self.earn(4)  # coin, and Hearth levels
        for _ in range(6):
            self.book.hearth.stoke()
            self.now += timedelta(days=1)
        before = self.book.taproom.state()
        self.assertGreaterEqual(before.warmth, Upgrade.RUGS.warmth)
        with self.assertRaisesRegex(UserError, "fittings"):
            self.book.taproom.upgrade(Upgrade.RUGS)
        from numbergoup.games.forge import Metal, Quality

        self.book.forge.keep(Metal.IRON, Quality.MASTERWORK)
        self.book.forge.keep(Metal.IRON, Quality.MASTERWORK)
        before = self.book.taproom.state()
        self.book.taproom.upgrade(Upgrade.RUGS)
        after = self.book.taproom.state()
        self.assertEqual(after.warmth, before.warmth - Upgrade.RUGS.warmth)
        self.assertAlmostEqual(after.rate, before.rate + 2.0 * after.tier.multiplier)

    def test_the_fire_syncs(self) -> None:
        phone = self.open("b.db")
        self.addCleanup(phone.close)
        self.book.hearth.stoke()
        phone.merge(self.book.changes_since())
        self.assertTrue(phone.hearth.state().burning)
        self.now += timedelta(hours=1)
        phone.hearth.stoke()  # topped up on the phone an hour later
        self.book.merge(phone.changes_since())
        self.now += timedelta(hours=1)
        self.assertEqual(self.book.hearth.state().warmth, phone.hearth.state().warmth)
        self.assertEqual(self.book.hearth.state().warmth, 2)


if __name__ == "__main__":
    unittest.main()
