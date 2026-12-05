"""Tests for the Storefront's rules: customers, selling, haggling, stock and the day."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.games.arcade.core import STEPS_A_SECOND, Control, Phase, replay
from numbergoup.games.store import (
    CRATE,
    DAY,
    DELIVERY,
    FIRST_AT,
    GOODS,
    MOST_STOCK,
    QUEUE,
    STARS,
    START_COIN,
    START_STOCK,
    Customer,
    Good,
    Note,
    Store,
)
from numbergoup.games.store_layout import SPOTS, TALL, WIDE, Box, StoreLayout


def run(game: Store, seconds: float) -> None:
    for _ in range(round(seconds * STEPS_A_SECOND)):
        game.step()


def opened(seed: int = 1) -> Store:
    game = Store(seed)
    game.press(Control.ACTION)
    game.release(Control.ACTION)
    return game


def wanting(game: Store, good: Good, offer: int, limit: int, patience: float = 30.0) -> Customer:
    customer = Customer(good, offer, limit, patience, patience)
    game.queue.insert(0, customer)
    return customer


class OpeningTests(unittest.TestCase):
    def test_it_waits_for_a_move_then_customers_come_in(self) -> None:
        game = Store(3)
        run(game, 5)
        self.assertIs(game.phase, Phase.READY, "nothing happens before it's opened")
        self.assertEqual(game.queue, [])
        game.press(Control.ACTION)
        self.assertIs(game.phase, Phase.PLAYING)
        self.assertEqual(game.coin, START_COIN, "the opening key doesn't also sell")
        run(game, FIRST_AT + 0.1)
        self.assertEqual(len(game.queue), 1)
        self.assertEqual(set(game.stock.values()), {START_STOCK})

    def test_a_click_opens_it_too(self) -> None:
        game = Store(3)
        game.point(5, 5)
        self.assertIs(game.phase, Phase.PLAYING)


class SellingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.game = opened()

    def test_handing_over_what_they_want_sells_it_at_their_offer(self) -> None:
        wanting(self.game, Good.CHEESE, 5, 7)
        self.game.hand_over(GOODS.index(Good.CHEESE))
        self.assertEqual(self.game.coin, START_COIN + 5)
        self.assertEqual(self.game.stock[Good.CHEESE], START_STOCK - 1)
        self.assertEqual(self.game.score, 5)
        self.assertEqual(self.game.served, 1)
        self.assertEqual(self.game.queue, [])
        self.assertIs(self.game.showing, Note.SOLD)

    def test_the_wrong_good_tries_their_patience(self) -> None:
        customer = wanting(self.game, Good.ROPE, 12, 12, patience=10)
        self.game.hand_over(GOODS.index(Good.BREAD))
        self.assertLess(customer.patience, 10)
        self.assertEqual(self.game.coin, START_COIN)
        self.assertIs(self.game.showing, Note.WRONG)

    def test_nothing_is_sold_once_its_gone(self) -> None:
        self.game.stock[Good.BREAD] = 0
        wanting(self.game, Good.BREAD, 4, 4)
        self.game.hand_over(GOODS.index(Good.BREAD))
        self.assertIs(self.game.showing, Note.OUT)
        self.assertEqual(len(self.game.queue), 1)
        self.game.turn_away()
        self.assertEqual(self.game.queue, [])
        self.assertEqual(self.game.stars, STARS, "turning someone away costs no star")

    def test_keys_pick_a_shelf_and_sell_from_it(self) -> None:
        wanting(self.game, Good.CANDLES, 9, 9)
        for _ in range(GOODS.index(Good.CANDLES)):
            self.game.press(Control.RIGHT)
            self.game.release(Control.RIGHT)
        self.game.press(Control.ACTION)
        self.assertEqual(self.game.coin, START_COIN + 9)
        self.game.press(Control.LEFT)
        self.assertEqual(self.game.picked, GOODS.index(Good.CANDLES) - 1)

    def test_clicking_a_shelf_sells_from_it(self) -> None:
        wanting(self.game, Good.BREAD, 4, 4)
        shelf = WIDE.shelves[0]
        self.game.point(shelf.left + 1, shelf.top + 1)
        self.assertEqual(self.game.coin, START_COIN + 4)


def boxes(layout: StoreLayout) -> list[tuple[str, Box]]:
    """Return every part of ``layout`` that's a box, named."""
    named = [(f"shelf {i}", box) for i, box in enumerate(layout.shelves)]
    named += [(f"order {i}", box) for i, box in enumerate(layout.orders)]
    named += [("counter", layout.counter), ("deal", layout.deal)]
    named += [(f"spot {i}", box) for i, box in enumerate(layout.spots)]
    if layout.door is not None:
        named.append(("door", layout.door))
    return named


def overlap(a: Box, b: Box) -> bool:
    return (
        a.left < b.left + b.width
        and b.left < a.left + a.width
        and a.top < b.top + b.height
        and b.top < a.top + a.height
    )


class LayoutTests(unittest.TestCase):
    def test_both_layouts_fit_and_nothing_overlaps(self) -> None:
        for layout in (WIDE, TALL):
            named = boxes(layout)
            self.assertEqual(len(layout.shelves), len(GOODS))
            self.assertEqual(len(layout.spots), SPOTS)
            for name, box in named:
                inside = box.left >= 0 and box.top >= 0
                inside = inside and box.left + box.width <= layout.width
                self.assertTrue(inside and box.top + box.height <= layout.height, name)
                self.assertLess(box.top + box.height, layout.rule, f"{name} is over the status")
            for i, (name, box) in enumerate(named):
                for other, place in named[i + 1 :]:
                    self.assertFalse(overlap(box, place), f"{name} and {other}")
            deal = layout.deal
            for button in (layout.haggle, layout.away):
                self.assertTrue(button.left >= deal.left and button.top >= deal.top + 2.0)
                self.assertLessEqual(button.top + button.height, deal.top + deal.height)
            self.assertFalse(overlap(layout.haggle, layout.away))

    def test_the_upright_layout_is_taller_than_wide(self) -> None:
        game = Store(1, TALL)
        self.assertEqual((game.width, game.height), (TALL.width, TALL.height))
        self.assertGreater(game.height, game.width)
        self.assertTrue(TALL.touch)
        self.assertIsNone(TALL.door)

    def test_taps_on_the_upright_layout_sell_haggle_and_order(self) -> None:
        game = Store(1, TALL)
        game.point(*TALL.shelves[0].middle)  # (opens the shop)
        wanting(game, Good.CHEESE, 4, 7)
        game.point(*TALL.haggle.middle)
        self.assertEqual(game.front.offer if game.front else 0, 5)
        game.point(*TALL.shelves[GOODS.index(Good.CHEESE)].middle)
        self.assertEqual(game.coin, START_COIN + 5)
        game.point(*TALL.orders[0].middle)
        self.assertIn(Good.BREAD, game.arriving)
        wanting(game, Good.ROPE, 12, 12)
        game.point(*TALL.away.middle)
        self.assertEqual(game.queue, [])


class HagglingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.game = opened()

    def test_haggling_raises_the_offer_up_to_their_limit(self) -> None:
        customer = wanting(self.game, Good.ROPE, 8, 11)  # steps of 2 (a fifth of 12, rounded)
        self.game.haggle()
        self.game.haggle()
        self.assertEqual(customer.offer, 10, "8 → 10 was taken; 12 is past their 11")
        self.assertEqual(self.game.queue, [], "the second haggle went past their limit")
        self.assertIs(self.game.showing, Note.HUFF)

    def test_a_haggle_within_the_limit_is_taken(self) -> None:
        customer = wanting(self.game, Good.ROPE, 8, 11, patience=10)
        self.game.press(Control.UP)
        self.assertEqual(customer.offer, 10)
        self.assertLess(customer.patience, 10)
        self.game.hand_over(GOODS.index(Good.ROPE))
        self.assertEqual(self.game.coin, START_COIN + 10)


class PatienceTests(unittest.TestCase):
    def test_a_customer_who_waits_too_long_walks_out_and_costs_a_star(self) -> None:
        game = opened()
        game.next_at = DAY  # no one else comes in
        wanting(game, Good.BREAD, 4, 4, patience=1.0)
        behind = Customer(Good.BREAD, 4, 4, 1.0, 1.0)
        game.queue.append(behind)
        run(game, 1.1)
        self.assertEqual(game.queue, [behind], "the queue behind waits longer")
        self.assertEqual(game.stars, STARS - 1)
        self.assertIs(game.showing, Note.WALKED)

    def test_out_of_stars_shuts_the_shop(self) -> None:
        game = opened()
        game.next_at = DAY
        game.stars = 1
        wanting(game, Good.BREAD, 4, 4, patience=0.5)
        run(game, 1)
        self.assertTrue(game.over)
        self.assertFalse(game.closed)

    def test_a_full_shop_turns_newcomers_away(self) -> None:
        game = opened()
        for _ in range(QUEUE):
            wanting(game, Good.BREAD, 4, 4, patience=100)
        game.next_at = game.seconds
        run(game, 0.1)
        self.assertEqual(len(game.queue), QUEUE)


class StockTests(unittest.TestCase):
    def setUp(self) -> None:
        self.game = opened()
        self.game.next_at = DAY

    def test_a_crate_is_paid_for_now_and_arrives_later(self) -> None:
        self.game.stock[Good.BREAD] = 1
        self.game.order(0)
        self.assertEqual(self.game.coin, START_COIN - Good.BREAD.crate_cost)
        self.assertEqual(self.game.stock[Good.BREAD], 1)
        self.game.order(0)
        self.assertIs(self.game.showing, Note.ON_WAY)
        run(self.game, DELIVERY + 0.1)
        self.assertEqual(self.game.stock[Good.BREAD], 1 + CRATE)

    def test_a_full_shelf_or_an_empty_till_says_no(self) -> None:
        self.game.stock[Good.CHEESE] = MOST_STOCK - CRATE + 1
        self.game.order(1)
        self.assertIs(self.game.showing, Note.FULL)
        self.game.coin = 3
        self.game.stock[Good.ROPE] = 0
        self.game.order(3)
        self.assertIs(self.game.showing, Note.BROKE)
        self.assertEqual(self.game.coin, 3)

    def test_ordering_by_key_or_click(self) -> None:
        self.game.stock[Good.BREAD] = 0
        self.game.stock[Good.CHEESE] = 0
        self.game.press(Control.DOWN)
        button = WIDE.orders[1]
        self.game.point(button.left + 0.5, button.top + 0.5)
        self.assertEqual(set(self.game.arriving), {Good.BREAD, Good.CHEESE})


class DayTests(unittest.TestCase):
    def test_the_day_ends_at_closing(self) -> None:
        game = opened()
        game.stars = 1000  # nobody minds
        run(game, DAY + 0.1)
        self.assertTrue(game.over)
        self.assertTrue(game.closed)
        self.assertEqual(game.left, 0)

    def test_a_played_day_replays_the_same(self) -> None:
        game = opened(seed=9)
        for second in range(40):
            run(game, 1)
            front = game.front
            if front is not None and second % 3:
                shelf = WIDE.shelves[GOODS.index(front.good)]
                game.point(shelf.left + 1, shelf.top + 1)  # (a click: noted for the replay)
            elif second % 7 == 0:
                game.press(Control.DOWN)
                game.release(Control.DOWN)
        again = replay(Store, 9, game.inputs, game.ticks)
        self.assertEqual(
            (again.coin, again.served, again.stars), (game.coin, game.served, game.stars)
        )
        self.assertEqual(len(again.queue), len(game.queue))

    def test_customers_come_faster_later_in_the_day(self) -> None:
        early, late = opened(seed=4), opened(seed=4)
        late.stars = early.stars = 1000
        run(early, 30)
        late.ticks = round((DAY - 31) * STEPS_A_SECOND)
        late.next_at = late.seconds
        run(late, 30)
        self.assertGreater(late.visitors, early.visitors * 1.5)


if __name__ == "__main__":
    unittest.main()
