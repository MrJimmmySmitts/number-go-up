"""The Storefront, Kinship's game: a day behind a shop counter (no toolkit).

Four goods sit on shelves behind the counter. Customers come in through the
door and queue; the one at the front says what they want and what they'll pay.
Hand it over (click its shelf) to sell it at their offer, or **haggle** first:
each haggle raises the offer, but everyone has a limit they won't say, and
pushing past it sends them off without buying. Clicking the wrong shelf tries
their patience.

* **Patience.** The customer at the front loses patience steadily, the rest of
  the queue more slowly. One whose patience runs out walks out, and costs the
  shop a star; at no stars left the shop shuts early. Turning someone away
  (when what they want is gone) costs nothing but the sale.
* **Stock.** Each shelf holds a few of its good. Order a crate to fill it up:
  it costs coin up front and arrives a few seconds later.
* **The day** lasts :data:`DAY` seconds and gets busier as it goes: customers
  come more often and wait less.

The score is the coin made over the day (what's in the till at closing, less
what it opened with); the record is the best day.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from numbergoup.games.arcade.core import STEP, ArcadeGame, Control, Phase

WIDTH = 32.0
HEIGHT = 20.0
DAY = 150.0  # seconds from opening to closing
STARS = 5  # walkouts the shop can take, less one
START_COIN = 20
START_STOCK = 4
MOST_STOCK = 8
CRATE = 4  # goods in a crate
DELIVERY = 3.0  # seconds for a crate to arrive
QUEUE = 5  # customers waiting at once (more look in and leave)
FIRST_AT = 1.0  # when the first customer comes in
GAP = (4.0, 1.1)  # seconds between customers, at opening and at closing
PATIENCE = (12.0, 7.0)  # how long a customer waits, at opening and at closing
QUEUE_DRAIN = 0.5  # how fast the queue behind the front loses patience
WRONG_COST = 2.0  # patience lost to the wrong good
HAGGLE_COST = 1.5  # patience lost to a haggle
HAGGLE_STEP = 0.2  # a haggle raises the offer by this much of the price (at least 1)
HAGGLERS = 0.4  # how many customers open with a low offer
NOTE_FOR = 2.0  # seconds a note stays up


class Good(Enum):
    """Something the shop sells: (key, name, price, cost to the shop)."""

    BREAD = ("bread", "Bread", 4, 2)
    CHEESE = ("cheese", "Cheese", 6, 3)
    CANDLES = ("candles", "Candles", 9, 4)
    ROPE = ("rope", "Rope", 12, 6)

    def __init__(self, key: str, label: str, price: int, cost: int) -> None:
        """Unpack the member's value into named attributes."""
        self.key = key
        self.label = label
        self.price = price
        self.cost = cost

    @property
    def crate_cost(self) -> int:
        """Return what a crate of it costs."""
        return self.cost * CRATE


GOODS = tuple(Good)


class Note(Enum):
    """What just happened, for the shop to say."""

    SOLD = "sold"
    HAGGLED = "haggled"
    HUFF = "huff"  # haggled past their limit: gone without buying
    WRONG = "wrong"
    OUT = "out"  # the good they want has run out
    NO_ONE = "no_one"
    TURNED_AWAY = "turned_away"
    WALKED = "walked"
    ORDERED = "ordered"
    ON_WAY = "on_way"  # a crate is already coming
    FULL = "full"
    BROKE = "broke"  # not enough coin for a crate


@dataclass(frozen=True)
class Box:
    """A rectangle of the shop, in its units."""

    left: float
    top: float
    width: float
    height: float

    def holds(self, x: float, y: float) -> bool:
        """Return whether (``x``, ``y``) is inside."""
        return self.left <= x <= self.left + self.width and self.top <= y <= self.top + self.height


SHELF_PITCH = 7.6
SHELF_WIDTH = 7.0


def shelf_box(index: int) -> Box:
    """Return shelf ``index``'s place (behind the counter, left to right)."""
    return Box(1.0 + index * SHELF_PITCH, 1.0, SHELF_WIDTH, 5.6)


def order_box(index: int) -> Box:
    """Return the place of shelf ``index``'s Order button (below it)."""
    shelf = shelf_box(index)
    return Box(shelf.left + 0.6, 7.0, shelf.width - 1.2, 1.4)


COUNTER = Box(1.0, 9.3, 20.0, 0.8)
DEAL = Box(22.4, 9.0, 8.6, 4.6)  # what the front customer wants, and the buttons
HAGGLE_BOX = Box(22.7, 11.7, 3.9, 1.5)
AWAY_BOX = Box(26.8, 11.7, 3.9, 1.5)
DOOR = Box(25.0, 14.3, 6.0, 3.6)
STATUS_Y = 19.0


def spot(index: int) -> Box:
    """Return where the customer ``index`` places back in the queue stands."""
    return Box(1.5 + index * 4.1, 11.0, 3.4, 5.4)


@dataclass
class Customer:
    """Someone in the queue: what they want, what they'll pay, and how long they'll wait."""

    good: Good
    offer: int
    limit: int  # the most they'll pay (they don't say)
    patience: float
    most: float  # their patience when they came in

    @property
    def mood(self) -> float:
        """Return how much patience is left, 0 to 1."""
        return max(self.patience / self.most, 0.0)


class Store(ArcadeGame):
    """One day of the Storefront."""

    width = WIDTH
    height = HEIGHT

    def __init__(self, seed: int) -> None:
        """Open a shop with full-ish shelves and a little coin (the day starts on a move)."""
        super().__init__(seed)
        self.coin = START_COIN
        self.stars = STARS
        self.stock = dict.fromkeys(GOODS, START_STOCK)
        self.arriving: dict[Good, float] = {}  # crates on their way: when each arrives
        self.queue: list[Customer] = []
        self.picked = 0  # the shelf the keys point at
        self.served = 0
        self.visitors = 0  # everyone who came in (or looked in)
        self.closed = False  # the day ran its course (rather than the stars running out)
        self.next_at = FIRST_AT
        self.note: Note | None = None
        self.note_good: Good | None = None
        self.note_coin = 0
        self._note_until = 0.0

    # ----- the day -----

    @property
    def progress(self) -> float:
        """Return how far through the day it is, 0 to 1."""
        return min(self.seconds / DAY, 1.0)

    @property
    def left(self) -> float:
        """Return the seconds till closing."""
        return max(DAY - self.seconds, 0.0)

    @property
    def front(self) -> Customer | None:
        """Return the customer at the front of the queue (being served), if any."""
        return self.queue[0] if self.queue else None

    @property
    def showing(self) -> Note | None:
        """Return the note being shown now, if any."""
        return self.note if self.seconds < self._note_until else None

    def update(self) -> None:
        """Bring crates in, let customers in, wear their patience down; close at the end."""
        if self.seconds >= DAY:
            self.closed = True
            self.end()
            return
        for good, at in list(self.arriving.items()):
            if self.seconds >= at:
                del self.arriving[good]
                self.stock[good] = min(self.stock[good] + CRATE, MOST_STOCK)
        if self.seconds >= self.next_at:
            self._come_in()
        for place, customer in enumerate(self.queue):
            customer.patience -= STEP * (1.0 if place == 0 else QUEUE_DRAIN)
        walked = [customer for customer in self.queue if customer.patience <= 0]
        for customer in walked:
            self.queue.remove(customer)
            self.stars -= 1
            self._say(Note.WALKED, customer.good)
        if self.stars <= 0:
            self.end()

    def _come_in(self) -> None:
        busy = self.progress
        gap = GAP[0] + (GAP[1] - GAP[0]) * busy
        self.next_at = self.seconds + gap * self.random.uniform(0.7, 1.3)
        self.visitors += 1
        good = self.random.choice(GOODS)
        price = good.price
        if self.random.random() < HAGGLERS:
            offer = max(round(price * self.random.uniform(0.5, 0.8)), 1)
            limit = round(price * self.random.uniform(0.8, 1.3))
        else:
            offer = price
            limit = round(price * self.random.uniform(1.0, 1.5))
        patience = PATIENCE[0] + (PATIENCE[1] - PATIENCE[0]) * busy
        if len(self.queue) < QUEUE:  # (a full shop: they look in and leave)
            self.queue.append(Customer(good, offer, max(limit, offer), patience, patience))

    def _say(self, note: Note, good: Good | None = None, coin: int = 0) -> None:
        self.note, self.note_good, self.note_coin = note, good, coin
        self._note_until = self.seconds + NOTE_FOR

    def _score(self) -> None:
        self.score = max(self.coin - START_COIN, 0)

    # ----- serving -----

    def hand_over(self, index: int) -> None:
        """Hand the front customer the good on shelf ``index`` (selling it, if it's theirs)."""
        self.picked = index
        customer = self.front
        good = GOODS[index]
        if customer is None:
            self._say(Note.NO_ONE)
        elif good is not customer.good:
            customer.patience -= WRONG_COST
            self._say(Note.WRONG, customer.good)
        elif not self.stock[good]:
            self._say(Note.OUT, good)
        else:
            self.stock[good] -= 1
            self.coin += customer.offer
            self.served += 1
            self.queue.pop(0)
            self._say(Note.SOLD, good, customer.offer)
            self._score()

    def haggle(self) -> None:
        """Ask the front customer for more (they leave if it's past their limit)."""
        customer = self.front
        if customer is None:
            self._say(Note.NO_ONE)
            return
        asked = customer.offer + max(round(customer.good.price * HAGGLE_STEP), 1)
        if asked > customer.limit:
            self.queue.pop(0)
            self._say(Note.HUFF, customer.good)
        else:
            customer.offer = asked
            customer.patience -= HAGGLE_COST
            self._say(Note.HAGGLED, customer.good, asked)

    def turn_away(self) -> None:
        """Send the front customer off without buying (no star lost)."""
        customer = self.front
        if customer is None:
            self._say(Note.NO_ONE)
            return
        self.queue.pop(0)
        self._say(Note.TURNED_AWAY, customer.good)

    def order(self, index: int) -> None:
        """Order a crate for shelf ``index``: paid for now, on the shelf :data:`DELIVERY` later."""
        self.picked = index
        good = GOODS[index]
        if good in self.arriving:
            self._say(Note.ON_WAY, good)
        elif self.stock[good] > MOST_STOCK - CRATE:
            self._say(Note.FULL, good)
        elif self.coin < good.crate_cost:
            self._say(Note.BROKE, good, good.crate_cost)
        else:
            self.coin -= good.crate_cost
            self.arriving[good] = self.seconds + DELIVERY
            self._say(Note.ORDERED, good, good.crate_cost)
            self._score()

    # ----- input -----

    def pressed(self, control: Control) -> None:
        """Open on any key; then ← → pick a shelf, Enter sells, ↑ haggles, ↓ orders, X: away."""
        if self.phase is Phase.READY:
            self.start()
            return
        if control is Control.LEFT:
            self.picked = (self.picked - 1) % len(GOODS)
        elif control is Control.RIGHT:
            self.picked = (self.picked + 1) % len(GOODS)
        elif control is Control.ACTION:
            self.hand_over(self.picked)
        elif control is Control.UP:
            self.haggle()
        elif control is Control.DOWN:
            self.order(self.picked)
        elif control is Control.ALT:
            self.turn_away()

    def pointed(self, x: float, y: float, *, alt: bool) -> None:
        """Open on a click; then click a shelf to sell, Order to restock, or the deal's buttons."""
        del alt
        if self.phase is Phase.READY:
            self.start()
            return
        for index in range(len(GOODS)):
            if shelf_box(index).holds(x, y):
                self.hand_over(index)
                return
            if order_box(index).holds(x, y):
                self.order(index)
                return
        if HAGGLE_BOX.holds(x, y):
            self.haggle()
        elif AWAY_BOX.holds(x, y):
            self.turn_away()
