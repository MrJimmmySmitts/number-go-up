"""The games' prizes: earning cosmetic boxes, opening them, buying with shards, wearing.

Every change is an entry in the games' ledger
(:mod:`numbergoup.games.prizes.collection`), so prizes sync like coin. A box is
earned only by playing (a room cleared in Snake's levels, a good blade at the
forge); nothing is bought with coin or money.
"""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from numbergoup.domain.errors import UserError
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.ledger import utc_now
from numbergoup.games.prizes.catalogue import SHARDS, Cosmetic, Slot, pick
from numbergoup.games.prizes.collection import (
    BOX,
    BUY,
    GAME,
    OPEN,
    WEAR,
    Collection,
    box_data,
    build,
    buy_data,
    open_data,
    wear_data,
)
from numbergoup.service.hub import TOPIC_PRIZES, Hub
from numbergoup.storage.ledger import LedgerStore

TICK = timedelta(microseconds=1)


@dataclass(frozen=True)
class Opened:
    """What a box held: the cosmetic, and the shards it became if it was owned already."""

    cosmetic: Cosmetic
    shards: int  # 0: it's new

    @property
    def new(self) -> bool:
        """Return whether the cosmetic wasn't owned before."""
        return self.shards == 0


class PrizeService:
    """The boxes, cosmetics, shards and what's worn."""

    def __init__(
        self,
        hub: Hub,
        now: Callable[[], datetime] = utc_now,
        rng: random.Random | None = None,
    ) -> None:
        """Work with ``hub``'s database; ``now`` supplies the time, ``rng`` the boxes' luck."""
        self._hub = hub
        self._now = now
        self._rng = rng or random.SystemRandom()
        self._store = LedgerStore(hub.database)

    def collection(self) -> Collection:
        """Return the boxes, the cosmetics owned, the shards and what's worn."""
        return build(self._store.entries(GAME))

    def earn_box(self, cabinet: Cabinet) -> int:
        """Note a box earned in ``cabinet``; return how many of its boxes wait to be opened."""
        self._add(BOX, box_data(cabinet))
        return self.collection().boxes_for(cabinet)

    def open_box(self, cabinet: Cabinet) -> Opened:
        """Open one of ``cabinet``'s boxes; return what it held.

        Raises:
            UserError: if there's no box of ``cabinet``'s to open.
        """
        before = self.collection()
        if not before.boxes_for(cabinet):
            raise UserError(f"There's no {cabinet.label} box to open.")
        cosmetic = pick(cabinet, self._rng)
        self._add(OPEN, open_data(cosmetic))
        return Opened(cosmetic, SHARDS[cosmetic.rarity] if before.owns(cosmetic) else 0)

    def buy(self, cosmetic: Cosmetic) -> None:
        """Buy ``cosmetic`` with shards.

        Raises:
            UserError: if it's owned already, or there aren't enough shards.
        """
        collection = self.collection()
        if collection.owns(cosmetic):
            raise UserError(f"You have {cosmetic.name} already.")
        if not collection.can_buy(cosmetic):
            raise UserError(f"{cosmetic.name} needs more shards.")
        self._add(BUY, buy_data(cosmetic))

    def wear(self, cosmetic: Cosmetic) -> None:
        """Put ``cosmetic`` on, in its slot.

        Raises:
            UserError: if it isn't owned.
        """
        if not self.collection().owns(cosmetic):
            raise UserError(f"You don't have {cosmetic.name} yet.")
        self._add(WEAR, wear_data(cosmetic.cabinet, cosmetic.slot, cosmetic))

    def take_off(self, cabinet: Cabinet, slot: Slot) -> None:
        """Take off what's worn in ``cabinet``'s ``slot`` (back to the plain look)."""
        self._add(WEAR, wear_data(cabinet, slot, None))

    def _add(self, action: str, data: dict[str, object]) -> None:
        # Each entry comes after the last, even within the clock's tick: the order
        # decides what's worn (wear, then take off) and the shards a buy leaves.
        latest = max((entry.at for entry in self._store.entries(GAME)), default=None)
        now = self._now()
        self._store.add(GAME, action, now if latest is None else max(now, latest + TICK), data)
        self._hub.notify(TOPIC_PRIZES)
