"""Tests for the games' prizes: the catalogue, the collection from the ledger, the service."""

from __future__ import annotations

import os
import random
import sys
import tempfile
import unittest
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.domain.errors import UserError
from numbergoup.domain.rarity import Rarity
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.ledger import Entry
from numbergoup.games.prizes import catalogue
from numbergoup.games.prizes.catalogue import (
    BY_KEY,
    CATALOGUE,
    ODDS,
    PRICES,
    SHARDS,
    SLOTS,
    Slot,
    has_prizes,
    of,
    pick,
)
from numbergoup.games.prizes.collection import (
    BOX,
    BUY,
    GAME,
    OPEN,
    WEAR,
    box_data,
    build,
    buy_data,
    open_data,
    wear_data,
)
from numbergoup.service.book import Book
from numbergoup.service.hub import TOPIC_PRIZES
from numbergoup.storage.database import Database
from numbergoup.wording.prizes import (
    BUY as BUY_IT,
)
from numbergoup.wording.prizes import (
    TAKE_OFF,
    choices,
    odds_text,
    opened_text,
    summary_text,
)
from numbergoup.wording.prizes import (
    WEAR as WEAR_IT,
)

START = datetime(2026, 12, 5, 9, 0, tzinfo=UTC)
MOSS, SAND, GOLD = BY_KEY["snake.moss"], BY_KEY["snake.sand"], BY_KEY["snake.gold"]


def entries(*actions: tuple[str, dict[str, object]]) -> list[Entry]:
    """Return ledger entries for ``actions``, a minute apart."""
    return [
        Entry(GAME, action, START + timedelta(minutes=i), data, f"uid{i}")
        for i, (action, data) in enumerate(actions)
    ]


class CatalogueTests(unittest.TestCase):
    def test_every_cosmetic_has_its_own_key_and_a_colour(self) -> None:
        self.assertEqual(len(BY_KEY), len(CATALOGUE))
        for cosmetic in CATALOGUE:
            self.assertRegex(cosmetic.colour, r"^#[0-9a-f]{6}$", cosmetic.key)
        for cabinet, slots in SLOTS.items():
            with self.subTest(cabinet.label):
                self.assertEqual({c.slot for c in of(cabinet)}, set(slots), "every slot")
                self.assertEqual({c.rarity for c in of(cabinet)}, set(Rarity), "every rarity")
                self.assertTrue(has_prizes(cabinet))
                self.assertTrue(all(c.key.startswith(cabinet.key + ".") for c in of(cabinet)))
        self.assertEqual(set(Slot), {slot for slots in SLOTS.values() for slot in slots})
        self.assertFalse(has_prizes(Cabinet.MINES))

    def test_the_odds_and_prices(self) -> None:
        self.assertEqual(sum(ODDS.values()), 100)
        for rarity in Rarity:
            self.assertEqual(PRICES[rarity], SHARDS[rarity] * 5)
        rarer = [SHARDS[rarity] for rarity in Rarity]
        self.assertEqual(rarer, sorted(rarer), "rarer is worth more")

    def test_boxes_follow_the_odds(self) -> None:
        rng = random.Random(1)
        drawn = Counter(pick(Cabinet.SNAKE, rng).rarity for _ in range(10_000))
        self.assertAlmostEqual(drawn[Rarity.COMMON] / 10_000, 0.60, delta=0.03)
        self.assertAlmostEqual(drawn[Rarity.LEGENDARY] / 10_000, 0.01, delta=0.005)

    def test_a_rarity_the_game_lacks_gives_the_nearest_rarer(self) -> None:
        commons_and_gold = (*(c for c in CATALOGUE if c.rarity is Rarity.COMMON), GOLD)
        with mock.patch.object(catalogue, "CATALOGUE", commons_and_gold):
            rng = mock.Mock(wraps=random.Random(1))
            rng.choices.return_value = [Rarity.RARE]
            self.assertIs(pick(Cabinet.SNAKE, rng), GOLD)
            rng.choices.return_value = [Rarity.COMMON]
            self.assertIs(pick(Cabinet.SNAKE, rng).rarity, Rarity.COMMON)

    def test_a_game_without_cosmetics_has_no_boxes(self) -> None:
        with self.assertRaises(ValueError):
            pick(Cabinet.MINES, random.Random(1))


class CollectionTests(unittest.TestCase):
    def test_boxes_open_into_cosmetics_and_duplicates_into_shards(self) -> None:
        collection = build(
            entries(
                (BOX, box_data(Cabinet.SNAKE)),
                (BOX, box_data(Cabinet.SNAKE)),
                (BOX, box_data(Cabinet.SNAKE)),
                (OPEN, open_data(MOSS)),
                (OPEN, open_data(MOSS)),
            )
        )
        self.assertEqual(collection.boxes_for(Cabinet.SNAKE), 1)
        self.assertEqual(collection.owned, (MOSS,))
        self.assertEqual(collection.shards, SHARDS[MOSS.rarity])

    def test_shards_buy_a_chosen_cosmetic_at_the_price_paid(self) -> None:
        opens = [(OPEN, open_data(MOSS))] * 6
        collection = build(entries(*opens, (BUY, buy_data(SAND))))
        self.assertTrue(collection.owns(SAND))
        self.assertEqual(collection.shards, 5 * SHARDS[MOSS.rarity] - PRICES[SAND.rarity])
        self.assertFalse(collection.can_buy(SAND), "owned already")
        self.assertFalse(collection.can_buy(GOLD), "not enough shards")

    def test_wearing_and_taking_off(self) -> None:
        bought = [(OPEN, open_data(MOSS)), (OPEN, open_data(SAND))]
        collection = build(
            entries(
                *bought,
                (WEAR, wear_data(Cabinet.SNAKE, Slot.BODY, MOSS)),
                (WEAR, wear_data(Cabinet.SNAKE, Slot.BODY, SAND)),
                (WEAR, wear_data(Cabinet.SNAKE, Slot.APPLE, GOLD)),  # not owned
            )
        )
        self.assertEqual(collection.worn_in(Cabinet.SNAKE), {Slot.BODY: SAND})
        taken_off = build(
            entries(
                *bought,
                (WEAR, wear_data(Cabinet.SNAKE, Slot.BODY, SAND)),
                (WEAR, wear_data(Cabinet.SNAKE, Slot.BODY, None)),
            )
        )
        self.assertEqual(taken_off.worn_in(Cabinet.SNAKE), {})
        self.assertEqual(taken_off.worn_in(Cabinet.MINES), {})

    def test_entries_are_read_in_time_order_from_any_device(self) -> None:
        made = entries((BOX, box_data(Cabinet.SNAKE)), (OPEN, open_data(MOSS)))
        self.assertEqual(build(reversed(made)), build(made))

    def test_two_devices_opening_one_box_leave_none_not_fewer(self) -> None:
        collection = build(
            entries(
                (BOX, box_data(Cabinet.SNAKE)),
                (OPEN, open_data(MOSS)),
                (OPEN, open_data(SAND)),
            )
        )
        self.assertEqual(collection.boxes_for(Cabinet.SNAKE), 0)
        self.assertEqual(set(collection.owned), {MOSS, SAND})

    def test_a_cosmetic_is_worn_only_in_its_own_game(self) -> None:
        copper = BY_KEY["bricks.copper"]
        collection = build(
            entries(
                (OPEN, open_data(copper)),
                (WEAR, wear_data(Cabinet.SNAKE, Slot.BALL, copper)),
                (WEAR, wear_data(Cabinet.BRICKS, Slot.BODY, copper)),
            )
        )
        self.assertEqual(collection.worn, {})
        worn = build(
            entries(
                (OPEN, open_data(copper)), (WEAR, wear_data(Cabinet.BRICKS, Slot.BALL, copper))
            )
        )
        self.assertEqual(worn.worn_in(Cabinet.BRICKS), {Slot.BALL: copper})
        self.assertEqual(worn.worn_in(Cabinet.SNAKE), {})

    def test_hostile_entries_are_left_out(self) -> None:
        hostile = entries(
            (BOX, {"cabinet": "snake'; DROP TABLE ledger; --"}),
            (BOX, {"cabinet": ["snake"]}),
            (OPEN, {"cabinet": "snake", "cosmetic": "snake.nope"}),
            (OPEN, {"cabinet": "snake", "cosmetic": 7}),
            (OPEN, {"cabinet": "mines", "cosmetic": MOSS.key}),  # not that game's
            (BUY, {"cosmetic": GOLD.key, "price": -125}),
            (BUY, {"cosmetic": GOLD.key, "price": True}),
            (BUY, {"cosmetic": GOLD.key, "price": "free"}),
            (BUY, {"cosmetic": GOLD.key}),
            (WEAR, {"cabinet": "snake", "slot": "tail", "cosmetic": MOSS.key}),
            (WEAR, {"cabinet": "snake", "slot": ["body"], "cosmetic": MOSS.key}),
            (WEAR, {"cabinet": "snake", "slot": "head", "cosmetic": MOSS.key}),  # wrong slot
            ("steal", {"cabinet": "snake", "cosmetic": GOLD.key}),
        )
        collection = build(hostile)
        self.assertEqual(collection.boxes, {})
        self.assertEqual(collection.owned, ())
        self.assertEqual(collection.shards, 0)
        self.assertEqual(collection.worn, {})
        other = Entry("arcade", BOX, START, box_data(Cabinet.SNAKE))
        self.assertEqual(build([other]).boxes, {}, "another game's entries")


class PrizeServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.book = self.open("a.db")
        self.topics: list[str] = []
        self.book.subscribe(self.topics.append)

    def open(self, name: str) -> Book:
        book = Book(Database(Path(self._dir.name) / name), now=lambda: START)
        self.addCleanup(book.close)
        return book

    def test_earn_open_wear_and_take_off(self) -> None:
        prizes = self.book.prizes
        with self.assertRaises(UserError):
            prizes.open_box(Cabinet.SNAKE)
        self.assertEqual(prizes.earn_box(Cabinet.SNAKE), 1)
        self.assertEqual(prizes.earn_box(Cabinet.SNAKE), 2)
        with mock.patch.object(catalogue.random.Random, "choices", return_value=[Rarity.COMMON]):
            first = prizes.open_box(Cabinet.SNAKE)
        self.assertTrue(first.new)
        self.assertEqual(prizes.collection().owned, (first.cosmetic,))
        prizes.wear(first.cosmetic)
        worn = prizes.collection().worn_in(Cabinet.SNAKE)
        self.assertEqual(worn, {first.cosmetic.slot: first.cosmetic})
        prizes.take_off(Cabinet.SNAKE, first.cosmetic.slot)
        self.assertEqual(prizes.collection().worn_in(Cabinet.SNAKE), {})
        self.assertEqual(self.topics, [TOPIC_PRIZES] * 5)

    def test_a_duplicate_turns_into_shards_which_buy(self) -> None:
        prizes = self.book.prizes
        with mock.patch("numbergoup.service.prizes.pick", return_value=MOSS):
            for _ in range(6):
                prizes.earn_box(Cabinet.SNAKE)
            opened = [prizes.open_box(Cabinet.SNAKE) for _ in range(6)]
        self.assertTrue(opened[0].new)
        self.assertEqual(opened[1].shards, SHARDS[MOSS.rarity])
        self.assertEqual(prizes.collection().shards, 5)
        prizes.buy(SAND)
        self.assertTrue(prizes.collection().owns(SAND))
        with self.assertRaises(UserError):
            prizes.buy(SAND)
        with self.assertRaises(UserError):
            prizes.buy(GOLD)
        with self.assertRaises(UserError):
            prizes.wear(GOLD)

    def test_changes_keep_their_order_within_one_tick_of_the_clock(self) -> None:
        prizes = self.book.prizes  # (its clock stands still)
        with mock.patch("numbergoup.service.prizes.pick", return_value=MOSS):
            prizes.earn_box(Cabinet.SNAKE)
            prizes.open_box(Cabinet.SNAKE)
        for _ in range(10):
            prizes.wear(MOSS)
            prizes.take_off(Cabinet.SNAKE, Slot.BODY)
            self.assertEqual(prizes.collection().worn_in(Cabinet.SNAKE), {})

    def test_prizes_sync(self) -> None:
        self.book.prizes.earn_box(Cabinet.SNAKE)
        self.book.prizes.earn_box(Cabinet.SNAKE)
        opened = self.book.prizes.open_box(Cabinet.SNAKE)
        self.book.prizes.wear(opened.cosmetic)
        phone = self.open("b.db")
        heard: list[str] = []
        phone.subscribe(heard.append)
        phone.merge(self.book.changes_since())
        self.assertEqual(phone.prizes.collection(), self.book.prizes.collection())
        self.assertIn(TOPIC_PRIZES, heard)


class WordingTests(unittest.TestCase):
    def test_the_window_offers_wear_take_off_or_buy(self) -> None:
        opens = [(OPEN, open_data(MOSS))] * 6
        collection = build(
            entries(
                *opens,
                (OPEN, open_data(SAND)),
                (WEAR, wear_data(Cabinet.SNAKE, Slot.BODY, MOSS)),
            )
        )
        rows = dict(choices(collection, Cabinet.SNAKE))
        self.assertEqual(list(rows), list(SLOTS[Cabinet.SNAKE]))
        by_key = {c.cosmetic.key: c for slot_choices in rows.values() for c in slot_choices}
        self.assertEqual(by_key[MOSS.key].action, TAKE_OFF)
        self.assertEqual(by_key[SAND.key].action, WEAR_IT)
        self.assertEqual(by_key[GOLD.key].action, BUY_IT)
        self.assertFalse(by_key[GOLD.key].enabled)
        self.assertTrue(by_key["snake.pebble"].enabled, "5 shards buy a common")
        self.assertEqual(by_key["snake.pebble"].button, "Buy · 5 shards")
        self.assertEqual(summary_text(collection, Cabinet.SNAKE), "0 boxes to open  ·  5 shards")
        self.assertIn("Legendary 1%", odds_text())

    def test_what_a_box_held(self) -> None:
        from numbergoup.service.prizes import Opened

        self.assertEqual(opened_text(Opened(GOLD, 0)), "You got Gold (Legendary party)!")
        self.assertEqual(opened_text(Opened(MOSS, 1)), "Moss again: +1 shard.")


if __name__ == "__main__":
    unittest.main()
