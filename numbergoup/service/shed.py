"""The Garden Shed: what it looks like now, and tending it.

The shed is worked out from its ledger entries (:func:`numbergoup.games.shed.shed.build`).
Working it out from the start each time would get slower as the shed gets older,
so the service keeps the last one and moves it on: by the time passed, and by any
new entries that come after it. Only an entry from before it (one synced in
from another device) means working it out again from the start.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from numbergoup.domain.errors import UserError
from numbergoup.games.ledger import Entry, utc_now
from numbergoup.games.shed.shed import GAME, Act, Shed, build, hours
from numbergoup.service.hub import TOPIC_SHED, Hub
from numbergoup.storage.ledger import LedgerStore


class ShedService:
    """The Garden Shed."""

    def __init__(self, hub: Hub, now: Callable[[], datetime] = utc_now) -> None:
        """Work with ``hub``'s database; ``now`` supplies the time (UTC)."""
        self._hub = hub
        self._now = now
        self._store = LedgerStore(hub.database)
        self._shed: Shed | None = None
        self._known: set[str] = set()
        self.rebuilds = 0  # how many times it was worked out from the start (for tests)

    def state(self) -> Shed:
        """Return the shed as it is now."""
        entries = self._store.entries(GAME)
        new = sorted((e for e in entries if e.uid not in self._known), key=lambda e: e.order)
        shed = self._shed
        if shed is None or any(hours(entry.at) < shed.clock for entry in new):
            shed = self._rebuild(entries)
        else:
            self._play(shed, new)
        shed.wait(hours(self._now()))
        return shed

    def _rebuild(self, entries: list[Entry]) -> Shed:
        self.rebuilds += 1
        self._shed = build(entries, self._now())
        self._known = {entry.uid for entry in entries}
        return self._shed

    def _play(self, shed: Shed, entries: list[Entry]) -> None:
        for entry in entries:
            act = Act.of(entry)
            self._known.add(entry.uid)
            if act is not None:
                shed.wait(hours(entry.at))
                shed.apply(act, entry)

    def act(self, act: Act) -> None:
        """Do ``act`` now.

        Raises:
            UserError: if it can't be done now (saying why).
        """
        reason = self.state().why_not(act)
        if reason is not None:
            raise UserError(reason)
        self._store.add(GAME, act.action, self._now(), act.data())
        self._hub.notify(TOPIC_SHED)
