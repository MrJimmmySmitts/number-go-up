"""The Storefront on screen: shelves, the counter, the queue and the door, in plain frames.

There's no art, on purpose: each shelf is a frame with its stock as pips, each
customer a placeholder box with what they want over it and a bar for their
patience, and the door a placeholder.
"""

from __future__ import annotations

from numbergoup.games.arcade.vector import Vec
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.store import (
    AWAY_BOX,
    COUNTER,
    DEAL,
    DOOR,
    GOODS,
    HAGGLE_BOX,
    MOST_STOCK,
    STARS,
    STATUS_Y,
    WIDTH,
    Box,
    Customer,
    Good,
    Note,
    Store,
    order_box,
    shelf_box,
    spot,
)
from numbergoup.palette import Palette
from numbergoup.ui_qt.arcade.score_bar import clock_text
from numbergoup.ui_qt.arcade.sketch import Sketch
from numbergoup.ui_qt.arcade.spec import GameSpec

SMALL = 0.55  # text, in units
PIP = 0.62  # a stock pip's size
PIPS_ACROSS = 4
STAR = "★"
NO_STAR = "☆"


def good_colour(good: Good, colours: Palette) -> str:
    """Return a good's colour (its pips and its customers' tags)."""
    shades = {
        Good.BREAD: colours.amber,
        Good.CHEESE: colours.green,
        Good.CANDLES: colours.purple,
        Good.ROPE: colours.primary,
    }
    return shades[good]


def note_text(game: Store) -> str:
    """Return what the shop says about what just happened ("" if nothing)."""
    note = game.showing
    good = game.note_good.label.lower() if game.note_good is not None else ""
    coin = game.note_coin
    words = {
        Note.SOLD: f"Sold the {good} for {coin}c",
        Note.HAGGLED: f"They'll pay {coin}c",
        Note.HUFF: "Too much! They left without buying",
        Note.WRONG: f"Not that: they want {good}",
        Note.OUT: f"Out of {good}: order a crate, or turn them away",
        Note.NO_ONE: "No one's at the counter",
        Note.TURNED_AWAY: "Turned away",
        Note.WALKED: "A customer gave up and walked out",
        Note.ORDERED: f"Ordered a crate of {good} for {coin}c",
        Note.ON_WAY: f"A crate of {good} is on its way",
        Note.FULL: f"The {good} shelf is full enough",
        Note.BROKE: f"A crate of {good} costs {coin}c",
    }
    return words[note] if note is not None else ""


def _button(sketch: Sketch, box: Box, words: str, *, lit: bool = False) -> None:
    colours = sketch.colours
    fill = colours.primary_soft if lit else None
    sketch.box(
        box.left, box.top, box.width, box.height, line=colours.border, fill=fill, radius=0.25
    )
    middle = box.left + box.width / 2, box.top + box.height / 2
    sketch.text(*middle, words, points=sketch.points(SMALL * 0.85))


def _shelf(sketch: Sketch, game: Store, index: int, good: Good) -> None:
    colours = sketch.colours
    box = shelf_box(index)
    picked = index == game.picked
    line = colours.primary if picked else colours.border
    sketch.box(box.left, box.top, box.width, box.height, line=line, radius=0.3)
    if picked:  # a doubled frame: the shelf the keys point at
        inset = 0.1
        sketch.box(box.left + inset, box.top + inset, box.width - 2 * inset,
                   box.height - 2 * inset, line=colours.primary, radius=0.25)  # fmt: skip
    middle = box.left + box.width / 2
    size = sketch.points(SMALL)
    sketch.text(middle, box.top + 0.7, good.label, points=size, bold=True)
    sketch.text(middle, box.top + 1.5, f"{good.price}c", colour=colours.muted, points=size * 0.85)
    stock = game.stock[good]
    gap = 0.3
    across = PIPS_ACROSS * PIP + (PIPS_ACROSS - 1) * gap
    for pip in range(MOST_STOCK):
        row, column = divmod(pip, PIPS_ACROSS)
        x = middle - across / 2 + column * (PIP + gap)
        y = box.top + 2.4 + row * (PIP + gap)
        fill = good_colour(good, colours) if pip < stock else colours.track
        sketch.box(x, y, PIP, PIP, fill=fill, radius=0.12)
    if not stock:
        sketch.text(middle, box.top + 4.6, "Sold out", colour=colours.red, points=size, bold=True)
    button = order_box(index)
    if good in game.arriving:
        due = game.arriving[good] - game.seconds
        _button(sketch, button, f"Arriving {max(due, 0):.0f}s", lit=True)
    else:
        _button(sketch, button, f"Order {good.crate_cost}c")


def _customer(sketch: Sketch, place: int, customer: Customer) -> None:
    colours = sketch.colours
    box = spot(place)
    middle = box.left + box.width / 2
    tag = 1.0
    sketch.box(box.left, box.top, box.width, tag, fill=good_colour(customer.good, colours),
               radius=0.2)  # fmt: skip
    sketch.text(middle, box.top + tag / 2, customer.good.label, colour=colours.on_primary,
                points=sketch.points(SMALL * 0.8), bold=True)  # fmt: skip
    body = box.top + tag + 0.25
    bar = 0.3
    sketch.box(box.left, body, box.width, bar, fill=colours.track, radius=bar / 2)
    mood = customer.mood
    shade = colours.green if mood > 0.5 else colours.amber if mood > 0.25 else colours.red
    if mood > 0:
        sketch.box(box.left, body, box.width * mood, bar, fill=shade, radius=bar / 2)
    top = body + bar + 0.25
    sketch.placeholder(box.left, top, box.width, box.top + box.height - top)
    if place == 0:
        sketch.box(box.left - 0.2, box.top - 0.2, box.width + 0.4, box.height + 0.4,
                   line=colours.primary, radius=0.3)  # fmt: skip


def _deal(sketch: Sketch, game: Store) -> None:
    colours = sketch.colours
    sketch.box(DEAL.left, DEAL.top, DEAL.width, DEAL.height, line=colours.border, radius=0.3)
    middle = DEAL.left + DEAL.width / 2
    size = sketch.points(SMALL)
    front = game.front
    if front is None or game.over:
        words = "Closed" if game.over else "Waiting for customers"
        sketch.text(middle, DEAL.top + 1.4, words, colour=colours.muted, points=size)
        return
    sketch.text(middle, DEAL.top + 0.7, f"Wants {front.good.label.lower()}", points=size,
                bold=True)  # fmt: skip
    offer = f"Offers {front.offer}c  (price {front.good.price}c)"
    sketch.text(middle, DEAL.top + 1.6, offer, colour=colours.muted, points=size * 0.9)
    _button(sketch, HAGGLE_BOX, "Haggle")
    _button(sketch, AWAY_BOX, "Turn away")


def _status(sketch: Sketch, game: Store) -> None:
    colours = sketch.colours
    size = sketch.points(SMALL)
    stars = STAR * max(game.stars, 0) + NO_STAR * (STARS - max(game.stars, 0))
    sketch.text(3.6, STATUS_Y, f"Till {game.coin}c", points=size, bold=True)
    sketch.text(8.4, STATUS_Y, stars, colour=colours.amber, points=size)
    note = note_text(game)
    if note:
        sketch.text(WIDTH / 2 + 1.5, STATUS_Y, note, colour=colours.primary, points=size)
    clock = f"Closes in {clock_text(game.left)}"
    sketch.text(WIDTH - 3.6, STATUS_Y, clock, colour=colours.muted, points=size)


def _closed(sketch: Sketch, game: Store) -> None:
    colours = sketch.colours
    left, top, width, height = 1.2, 10.9, 20.0, 6.6
    sketch.box(left, top, width, height, line=colours.border, fill=colours.surface, radius=0.4)
    middle = left + width / 2
    size = sketch.points(SMALL * 1.2)
    title = "Closed for the day" if game.closed else "Out of stars: the shop shut early"
    sketch.text(middle, top + 1.3, title, points=size, bold=True)
    made = f"Made {game.score}c  ·  served {game.served} of {game.visitors}"
    sketch.text(middle, top + 3.0, made, points=size * 0.9)
    again = "Enter for a new day"
    sketch.text(middle, top + 4.7, again, colour=colours.muted, points=size * 0.85)


def draw(sketch: Sketch, game: Store) -> None:
    """Draw the shop: shelves, counter, the deal, the queue, the door and the status line."""
    colours = sketch.colours
    sketch.frame(0, 0, game.width, game.height)
    for index, good in enumerate(GOODS):
        _shelf(sketch, game, index, good)
    sketch.box(COUNTER.left, COUNTER.top, COUNTER.width, COUNTER.height, fill=colours.track,
               line=colours.border, radius=0.2)  # fmt: skip
    sketch.text(COUNTER.left + COUNTER.width / 2, COUNTER.top + COUNTER.height / 2, "Counter",
                colour=colours.muted, points=sketch.points(SMALL * 0.8))  # fmt: skip
    _deal(sketch, game)
    sketch.placeholder(DOOR.left, DOOR.top, DOOR.width, DOOR.height, "Door")
    if not game.over:  # (once it's shut, the summary stands where the queue was)
        for place, customer in enumerate(game.queue):
            _customer(sketch, place, customer)
    sketch.line(Vec(1.0, STATUS_Y - 0.9), Vec(WIDTH - 1.0, STATUS_Y - 0.9), colour=colours.border,
                width=1.0)  # fmt: skip
    _status(sketch, game)
    if game.over:
        _closed(sketch, game)


def make(seed: int, variant: str) -> Store:
    """Return a new day (the shop has no variants)."""
    del variant
    return Store(seed)


SPEC = GameSpec(
    Cabinet.STORE,
    make,
    draw,
    "Click a shelf to sell the customer what they want  ·  Haggle asks for more (too much and"
    " they leave)  ·  Order restocks  ·  keys: ← → pick a shelf, Enter sells, ↑ haggles,"
    " ↓ orders, X turns away",
    ready="Click or press Enter to open the shop",
    counter="MADE",
    over_banner=False,
    banner_at=13.7,
)
