"""Tests for the Forge and the Taproom's upgrades: rules, services and syncing."""

from __future__ import annotations

import os
import random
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
from numbergoup.games import taproom
from numbergoup.games.forge import (
    FORGE,
    GAME,
    HIT,
    MISS,
    STRIKES,
    SWEET,
    Metal,
    Quality,
    Round,
    band_width,
    build,
    daily_pieces,
    fittings_for,
    marker_at,
    quality_for,
    strike_score,
    why_not_keep,
)
from numbergoup.games.ledger import Entry
from numbergoup.games.taproom import CAP_HOURS, Room
from numbergoup.games.upgrades import Upgrade, extra_hours, extra_rate, why_not_upgrade
from numbergoup.service.book import Book
from numbergoup.service.forge import NOT_BUILT
from numbergoup.service.hub import TOPIC_TAPROOM
from numbergoup.storage.database import Database

START = datetime(2026, 12, 3, 8, 0, tzinfo=UTC)


def at(hours: float) -> datetime:
    return START + timedelta(hours=hours)


def piece(hours: float, metal: str = "iron", quality: str = "fine", uid: str = "") -> Entry:
    return Entry(GAME, FORGE, at(hours), {"metal": metal, "quality": quality}, uid)


class RuleTests(unittest.TestCase):
    def test_score_quality_and_fittings(self) -> None:
        rough, fine, best = Quality.ROUGH, Quality.FINE, Quality.MASTERWORK
        self.assertEqual(
            [quality_for(score) for score in (0, 2, 3, 6, 8, 9, 10)],
            [None, None, rough, fine, fine, best, best],
        )
        self.assertEqual(fittings_for(Metal.IRON, Quality.ROUGH), 1)
        self.assertEqual(fittings_for(Metal.STEEL, Quality.FINE), 4)
        self.assertEqual(fittings_for(Metal.MITHRIL, Quality.MASTERWORK), 12)

    def test_might_widens_the_band_and_keeps_more_pieces(self) -> None:
        self.assertAlmostEqual(band_width(1), 0.12)
        self.assertAlmostEqual(band_width(6), 0.17)
        self.assertAlmostEqual(band_width(200), 0.30)
        self.assertEqual([daily_pieces(m) for m in (1, 2, 3, 9, 99)], [3, 3, 4, 6, 10])

    def test_the_marker_sweeps_back_and_forth(self) -> None:
        sweep = 1 / Metal.IRON.speed
        self.assertAlmostEqual(marker_at(0, Metal.IRON), 0.0)
        self.assertAlmostEqual(marker_at(sweep / 2, Metal.IRON), 0.5)
        self.assertAlmostEqual(marker_at(sweep, Metal.IRON), 1.0)
        self.assertAlmostEqual(marker_at(sweep * 1.5, Metal.IRON), 0.5)
        self.assertAlmostEqual(marker_at(sweep * 2, Metal.IRON), 0.0)
        self.assertLess(1 / Metal.MITHRIL.speed, sweep, "harder metals move faster")

    def test_a_strike_scores_by_how_close_it_is(self) -> None:
        self.assertEqual(strike_score(0.5, 0.5, 0.12), SWEET)
        self.assertEqual(strike_score(0.519, 0.5, 0.12), SWEET)
        self.assertEqual(strike_score(0.45, 0.5, 0.12), HIT)
        self.assertEqual(strike_score(0.57, 0.5, 0.12), MISS)

    def test_a_round_takes_five_strikes_and_moves_the_band(self) -> None:
        round_ = Round(Metal.IRON, 0.12, random.Random(4))
        centres = []
        while not round_.done:
            centres.append(round_.centre)
            self.assertEqual(round_.strike(round_.centre), SWEET)
        self.assertEqual(len(centres), STRIKES)
        self.assertGreater(len(set(centres)), 1, "the band moves")
        self.assertTrue(all(0.06 <= c <= 0.94 for c in centres), "the band stays on the anvil")
        self.assertEqual(round_.strike(0.5), MISS, "no strikes after the last")
        self.assertEqual((round_.score, round_.quality), (10, Quality.MASTERWORK))

    def test_pieces_from_the_entries_and_the_daily_limit(self) -> None:
        forge = build(
            [
                piece(0, "iron", "rough"),
                piece(1, "steel", "masterwork"),
                piece(2, "tin", "fine"),  # no such metal
                piece(3, "iron", "shoddy"),  # no such quality
                Entry(GAME, "melt", at(4), {"metal": "iron", "quality": "fine"}),
                piece(30, "iron", "fine"),
            ]
        )
        self.assertEqual(len(forge.pieces), 3)
        self.assertEqual(forge.fittings_made, 1 + 6 + 2)
        day = at(0).astimezone().date()
        self.assertEqual(forge.made_on(day), 2)
        self.assertIsNone(why_not_keep(forge, Metal.IRON, 1, day))
        self.assertIn("Might level 5", why_not_keep(forge, Metal.STEEL, 4, day) or "")
        full = build([piece(0), piece(0.1), piece(0.2)])
        self.assertIn("practice", why_not_keep(full, Metal.IRON, 1, day) or "")
        self.assertIsNone(why_not_keep(full, Metal.IRON, 3, day), "Might 3 keeps four a day")


class UpgradeRuleTests(unittest.TestCase):
    def test_what_upgrades_add_and_need(self) -> None:
        self.assertEqual(extra_rate([Upgrade.BARRELS, Upgrade.TAPS]), 3.0)
        self.assertEqual(extra_hours([Upgrade.CELLAR]), 4)
        self.assertIn("4 fittings", why_not_upgrade(Upgrade.BARRELS, [], 999, 3) or "")
        self.assertIn("60 coin", why_not_upgrade(Upgrade.BARRELS, [], 59, 4) or "")
        self.assertIsNone(why_not_upgrade(Upgrade.BARRELS, [], 60, 4))
        self.assertIn(
            "Already", why_not_upgrade(Upgrade.BARRELS, [Upgrade.BARRELS], 999, 99) or ""
        )

    def test_the_taproom_counts_upgrades_once_and_their_cap(self) -> None:
        def entry(action: str, when: float, **data: object) -> Entry:
            return Entry(taproom.GAME, action, at(when), dict(data))

        built = taproom.build(
            [
                entry(taproom.FOUND, 0),
                entry(taproom.UPGRADE, 1, upgrade="cellar", price=120, fittings=8),
                entry(taproom.UPGRADE, 2, upgrade="cellar", price=120, fittings=8),
                entry(taproom.COLLECT, 20, rate=1.0, hours=12),
                entry(taproom.COLLECT, 40, rate=1.0),  # before upgrades: the old cap
            ]
        )
        self.assertEqual((built.spent, built.fittings_spent), (120, 8))
        self.assertEqual(built.cap_hours, CAP_HOURS + 4)
        self.assertEqual(built.collected, 12 + CAP_HOURS)
        self.assertEqual(built.waiting(at(60), 1.0), 12)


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

    def earn(self, book: Book, *titles: str) -> None:
        for title in titles:
            task = book.tasks.add(title, Rarity.LEGENDARY, (Skill.WITS,))
            book.tasks.log(task.id)

    def build_forge(self, book: Book) -> None:
        self.earn(book, "Swim across the bay", "Climb the old hill", "Read a whole book")
        book.taproom.buy(Room.FORGE)

    def test_the_forge_needs_its_room(self) -> None:
        state = self.book.forge.state()
        self.assertFalse(state.built)
        with self.assertRaisesRegex(UserError, NOT_BUILT):
            self.book.forge.new_round(Metal.IRON)
        with self.assertRaisesRegex(UserError, NOT_BUILT):
            self.book.forge.keep(Metal.IRON, Quality.FINE)
        self.build_forge(self.book)
        self.assertTrue(self.book.forge.state().built)

    def test_rounds_use_the_might_band_and_the_metal(self) -> None:
        self.build_forge(self.book)
        round_ = self.book.forge.new_round(Metal.IRON, random.Random(1))
        self.assertAlmostEqual(round_.width, band_width(1))
        with self.assertRaisesRegex(UserError, "Might level 5"):
            self.book.forge.new_round(Metal.STEEL)
        state = self.book.forge.state()
        self.assertIsNone(state.metals[0].reason)
        self.assertIn("Might level 10", state.metals[2].reason or "")

    def test_keeping_pieces_up_to_the_daily_limit(self) -> None:
        self.build_forge(self.book)
        topics: list[str] = []
        self.book.subscribe(topics.append)
        self.assertEqual(self.book.forge.keep(Metal.IRON, Quality.MASTERWORK), 3)
        self.assertEqual(topics, [TOPIC_TAPROOM])
        self.book.forge.keep(Metal.IRON, Quality.FINE)
        self.book.forge.keep(Metal.IRON, Quality.ROUGH)
        state = self.book.forge.state()
        self.assertEqual((state.made_today, state.daily_pieces, state.fittings), (3, 3, 6))
        self.assertTrue(state.practice)
        with self.assertRaisesRegex(UserError, "practice"):
            self.book.forge.keep(Metal.IRON, Quality.FINE)
        self.now += timedelta(days=1)
        self.assertFalse(self.book.forge.state().practice, "a new day")
        self.book.forge.keep(Metal.IRON, Quality.FINE)
        self.assertEqual(self.book.forge.state().fittings, 8)

    def test_fittings_and_coin_buy_upgrades(self) -> None:
        self.build_forge(self.book)
        self.earn(self.book, "Cook a big dinner", "Walk to the coast")
        before = self.book.taproom.state()
        self.assertIn("fittings", before.upgrades[0].reason or "")
        self.book.forge.keep(Metal.IRON, Quality.FINE)
        self.book.forge.keep(Metal.IRON, Quality.ROUGH)
        with self.assertRaisesRegex(UserError, "4 fittings"):
            self.book.taproom.upgrade(Upgrade.BARRELS)
        self.book.forge.keep(Metal.IRON, Quality.ROUGH)
        coin = self.book.taproom.coin()
        self.book.taproom.upgrade(Upgrade.BARRELS)
        after = self.book.taproom.state()
        self.assertEqual(after.coin, coin - Upgrade.BARRELS.price)
        self.assertEqual(after.fittings, 0)
        self.assertTrue(after.upgrades[0].bought)
        self.assertAlmostEqual(after.rate, before.rate + 1.0)
        self.assertEqual(self.book.forge.state().fittings, 0)
        with self.assertRaisesRegex(UserError, "Already"):
            self.book.taproom.upgrade(Upgrade.BARRELS)

    def test_the_cellar_lets_takings_pile_up_longer(self) -> None:
        self.build_forge(self.book)
        self.earn(self.book, "Cook a big dinner", "Walk to the coast", "Plant a tree")
        for _ in range(3):
            self.book.forge.keep(Metal.IRON, Quality.MASTERWORK)
        self.book.taproom.upgrade(Upgrade.CELLAR)
        state = self.book.taproom.state()
        self.assertEqual(state.cap_hours, CAP_HOURS + 4)
        self.assertEqual(state.cap, int(state.rate * (CAP_HOURS + 4)))
        self.book.taproom.collect()
        self.now += timedelta(hours=20)
        self.assertEqual(self.book.taproom.collect(), int(state.rate * 12))

    def test_the_forge_syncs(self) -> None:
        phone = self.open("b.db")
        try:
            self.build_forge(self.book)
            self.book.forge.keep(Metal.IRON, Quality.FINE)
            phone.merge(self.book.changes_since())
            self.assertTrue(phone.forge.state().built)
            phone.forge.keep(Metal.IRON, Quality.MASTERWORK)
            self.book.merge(phone.changes_since())
            state = self.book.forge.state()
            self.assertEqual((state.made_today, state.fittings), (2, 5))
        finally:
            phone.close()


if __name__ == "__main__":
    unittest.main()
