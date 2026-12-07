"""The Greenhouse: what it looks like now, and tending it.

The Greenhouse is its own game (`greenhouse`), which the app imports. Its rules
work it out from what was done in it; here, what was done is the profile's
ledger entries under ``shed`` (the key the Garden Shed had, so gardens grown
before the rename carry on), which sync like everything else. A
:class:`greenhouse.tracker.Tracker` keeps it up to date without working it out
from the start each time.

The character's level is the gardener's: it opens the stands and seeds
(:func:`greenhouse.levels.why_locked`), checked only for something new.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from greenhouse.greenhouse import Act, Greenhouse
from greenhouse.levels import why_locked
from greenhouse.tracker import Tracker

from numbergoup.domain.errors import UserError
from numbergoup.games.ledger import utc_now
from numbergoup.service.hub import TOPIC_SHED, Hub
from numbergoup.storage.ledger import LedgerStore

GAME = "shed"
"""The Greenhouse's entries in the ledger (the Garden Shed's key: never change it)."""


class ShedService:
    """The Greenhouse."""

    def __init__(
        self, hub: Hub, level: Callable[[], int], now: Callable[[], datetime] = utc_now
    ) -> None:
        """Work with ``hub``'s database; ``level`` gives the character's level, ``now`` UTC."""
        self._hub = hub
        self._level = level
        self._now = now
        self._store = LedgerStore(hub.database)
        self._tracker = Tracker()

    @property
    def rebuilds(self) -> int:
        """Return how many times it was worked out from the start (for tests)."""
        return self._tracker.rebuilds

    def state(self) -> Greenhouse:
        """Return the Greenhouse as it is now."""
        return self._tracker.state(self._store.entries(GAME), self._now())

    def level(self) -> int:
        """Return the gardener's level: the character's."""
        return self._level()

    def act(self, act: Act) -> None:
        """Do ``act`` now.

        Raises:
            UserError: if it can't be done now, or the level hasn't opened it (saying why).
        """
        greenhouse = self.state()
        reason = greenhouse.why_not(act) or why_locked(act, self.level(), greenhouse)
        if reason is not None:
            raise UserError(reason)
        self._store.add(GAME, act.action, self._now(), act.data())
        self._hub.notify(TOPIC_SHED)
