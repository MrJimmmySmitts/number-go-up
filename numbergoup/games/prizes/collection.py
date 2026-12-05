"""The prizes a player has, worked out from the ledger, so it syncs (no toolkit).

Like coin, nothing here is stored as a total. The ledger's ``prizes`` game has
an entry for each thing done, and the collection is worked out from them in
order:

* ``box``: a box earned in a game (``cabinet``).
* ``open``: a box of that game opened, and the ``cosmetic`` it held. One already
  owned turns into shards.
* ``buy``: a ``cosmetic`` bought with shards, at the ``price`` paid then.
* ``wear``: a ``cosmetic`` put on in its game's ``slot`` (``""``: taken off).

Entries come from other devices too, so each is checked and anything that
isn't right (an unknown game, slot or cosmetic, a price that isn't a whole
number) is left out. Two devices opening the same box before they sync each
open one: the boxes left never go below none.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from numbergoup.games.cabinets import Cabinet
from numbergoup.games.ledger import Entry
from numbergoup.games.prizes.catalogue import BY_KEY, PRICES, SHARDS, Cosmetic, Slot

GAME = "prizes"
BOX = "box"
OPEN = "open"
BUY = "buy"
WEAR = "wear"
SLOTS = {slot.key: slot for slot in Slot}


@dataclass(frozen=True)
class Collection:
    """The boxes waiting to be opened, the cosmetics owned, the shards, and what's worn."""

    boxes: dict[Cabinet, int] = field(default_factory=dict)
    owned: tuple[Cosmetic, ...] = ()
    shards: int = 0
    worn: dict[tuple[Cabinet, Slot], Cosmetic] = field(default_factory=dict)

    def boxes_for(self, cabinet: Cabinet) -> int:
        """Return how many of ``cabinet``'s boxes are waiting to be opened."""
        return self.boxes.get(cabinet, 0)

    def owns(self, cosmetic: Cosmetic) -> bool:
        """Return whether ``cosmetic`` is owned."""
        return cosmetic in self.owned

    def can_buy(self, cosmetic: Cosmetic) -> bool:
        """Return whether ``cosmetic`` can be bought: not owned, and the shards are there."""
        return not self.owns(cosmetic) and self.shards >= PRICES[cosmetic.rarity]

    def worn_in(self, cabinet: Cabinet) -> dict[Slot, Cosmetic]:
        """Return what's worn in ``cabinet``, by slot."""
        return {slot: c for (game, slot), c in self.worn.items() if game is cabinet}


def box_data(cabinet: Cabinet) -> dict[str, Any]:
    """Return a ``box`` entry's data."""
    return {"cabinet": cabinet.key}


def open_data(cosmetic: Cosmetic) -> dict[str, Any]:
    """Return an ``open`` entry's data."""
    return {"cabinet": cosmetic.cabinet.key, "cosmetic": cosmetic.key}


def buy_data(cosmetic: Cosmetic) -> dict[str, Any]:
    """Return a ``buy`` entry's data, at today's price."""
    return {"cosmetic": cosmetic.key, "price": PRICES[cosmetic.rarity]}


def wear_data(cabinet: Cabinet, slot: Slot, cosmetic: Cosmetic | None) -> dict[str, Any]:
    """Return a ``wear`` entry's data (``None``: take off what's worn in ``slot``)."""
    return {"cabinet": cabinet.key, "slot": slot.key, "cosmetic": cosmetic.key if cosmetic else ""}


class _Tally:
    """The collection as it's worked out, entry by entry."""

    def __init__(self) -> None:
        self.earned: dict[Cabinet, int] = {}
        self.opened: dict[Cabinet, int] = {}
        self.owned: list[Cosmetic] = []
        self.shards = 0
        self.worn: dict[tuple[Cabinet, Slot], Cosmetic] = {}

    def add(self, entry: Entry) -> None:
        data = entry.data
        cabinet = Cabinet.from_key(data.get("cabinet"))
        cosmetic = BY_KEY.get(data["cosmetic"]) if isinstance(data.get("cosmetic"), str) else None
        if entry.action == BOX and cabinet is not None:
            self.earned[cabinet] = self.earned.get(cabinet, 0) + 1
        elif entry.action == OPEN and cosmetic is not None and cosmetic.cabinet is cabinet:
            self.opened[cosmetic.cabinet] = self.opened.get(cosmetic.cabinet, 0) + 1
            self._gain(cosmetic)
        elif entry.action == BUY and cosmetic is not None:
            price = data.get("price")
            if isinstance(price, int) and not isinstance(price, bool) and price >= 0:
                self.shards -= price
                if cosmetic not in self.owned:
                    self.owned.append(cosmetic)
        elif entry.action == WEAR and cabinet is not None:
            slot = data.get("slot")
            place = SLOTS.get(slot) if isinstance(slot, str) else None
            self._wear(cabinet, place, data.get("cosmetic"), cosmetic)

    def _gain(self, cosmetic: Cosmetic) -> None:
        if cosmetic in self.owned:
            self.shards += SHARDS[cosmetic.rarity]
        else:
            self.owned.append(cosmetic)

    def _wear(
        self, cabinet: Cabinet, slot: Slot | None, key: object, cosmetic: Cosmetic | None
    ) -> None:
        if slot is None:
            return
        if key == "":
            self.worn.pop((cabinet, slot), None)
        elif cosmetic is not None and (cosmetic.cabinet, cosmetic.slot) == (cabinet, slot):
            self.worn[cabinet, slot] = cosmetic

    def collection(self) -> Collection:
        boxes = {
            cabinet: max(count - self.opened.get(cabinet, 0), 0)
            for cabinet, count in self.earned.items()
        }
        worn = {place: c for place, c in self.worn.items() if c in self.owned}
        return Collection(boxes, tuple(self.owned), self.shards, worn)


def build(entries: Iterable[Entry]) -> Collection:
    """Work out the collection from the ledger's ``entries`` (any order, any device)."""
    tally = _Tally()
    for entry in sorted((e for e in entries if e.game == GAME), key=lambda e: e.order):
        tally.add(entry)
    return tally.collection()
