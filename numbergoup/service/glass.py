"""The Hourglass's shards and crystals in the profile, from every device (Magical Locks').

They're entries in the ledger under ``locks`` (as the relics are:
:mod:`numbergoup.service.vaults`), so they sync like everything else: ``shards`` for those
a run earned, ``fill`` for those poured into an unlock's crystals. What an arcanist has is
worked out by going through them in order (:meth:`GlassService.glass`):

* What two devices each poured before they synced adds up, so nothing poured is lost.
* No more is poured than was earned until then, or than the crystals hold, nor into any
  Magical Locks doesn't know, and a number out of range is nothing: what comes from another
  device is checked.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any

from magicallocks.embed import Glass

from numbergoup.games.ledger import utc_now
from numbergoup.service.hub import Hub
from numbergoup.service.vaults import GAME
from numbergoup.storage.ledger import LedgerStore

SHARDS = "shards"
"""The action noting shards earned (its data: ``{"count": ...}``)."""

FILL = "fill"
"""The action noting shards poured (``{"key": the unlock's, "count": ...}``)."""

UNLOCK = "unlock"
"""What a trial version noted for an unlock bought whole (``{"key": ..., "cost": ...}``)."""

MOST_SHARDS = 500
"""The most one entry may earn or pour: more than a run has sectors, or a crystal holds."""


class GlassService:
    """The shards and crystals of the arcanist, on every device."""

    def __init__(self, hub: Hub, now: Callable[[], datetime] = utc_now) -> None:
        """Work with ``hub``'s database; ``now`` gives the time, in UTC."""
        self._now = now
        self._ledger = LedgerStore(hub.database)

    def glass(self) -> Glass:
        """Return the shards earned, and the crystals as they've been filled."""
        glass = Glass()
        entries = self._ledger.entries(GAME)
        for entry in sorted(entries, key=lambda each: (each.at, each.action != SHARDS, each.uid)):
            if entry.action == SHARDS:
                glass.earned += _whole(entry.data.get("count"))
            elif entry.action in (FILL, UNLOCK):
                key = entry.data.get("key")
                count = entry.data.get("count" if entry.action == FILL else "cost")
                if isinstance(key, str):
                    glass.fill(key, _whole(count))
        return glass

    def earn(self, shards: int) -> None:
        """Note ``shards`` earned."""
        if _whole(shards):
            self._ledger.add(GAME, SHARDS, self._now(), {"count": shards})

    def fill(self, key: str, shards: int) -> bool:
        """Pour ``shards`` into the unlock ``key``'s crystals; return whether any went in."""
        poured = self.glass().fill(key, _whole(shards))
        if poured:
            self._ledger.add(GAME, FILL, self._now(), {"key": key, "count": poured})
        return poured > 0


def _whole(value: Any) -> int:
    """Return ``value`` if it's a whole number from 1 to :data:`MOST_SHARDS`, or else 0."""
    if isinstance(value, bool) or not isinstance(value, int):
        return 0
    return value if 1 <= value <= MOST_SHARDS else 0
