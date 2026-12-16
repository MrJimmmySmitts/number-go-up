"""Coin: the balance the title bar and the phone show.

Coin is earned by finishing tasks (:mod:`numbergoup.games.coin`), by one-off rewards
(:mod:`numbergoup.domain.rewards`), plus what an older version's Taproom left in the
ledger (:mod:`numbergoup.games.taproom`).
The balance is never stored: it's worked out from the logs and the ledger, so
synced devices agree on it, and reading it changes nothing.
"""

from __future__ import annotations

from numbergoup.games.coin import task_coin
from numbergoup.games.taproom import GAME, taproom_coin
from numbergoup.service.hub import Hub
from numbergoup.service.rewards import RewardService
from numbergoup.storage.ledger import LedgerStore


class CoinService:
    """The coin there is to spend."""

    def __init__(self, hub: Hub) -> None:
        """Work with ``hub``'s database."""
        self._store = LedgerStore(hub.database)
        self._rewards = RewardService(hub)

    def balance(self) -> int:
        """Return the coin to spend now."""
        tasks = task_coin(self._store.tasks_done())
        return tasks + self._rewards.totals()[1] + taproom_coin(self._store.entries(GAME))
