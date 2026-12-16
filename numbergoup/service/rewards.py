"""Paying one-off rewards, and what they've paid altogether.

See :mod:`~numbergoup.domain.rewards` for what pays and how a reward is kept.
"""

from __future__ import annotations

from collections.abc import Iterable

from numbergoup.domain.rewards import GAME, REWARD, Reward, unique
from numbergoup.games.ledger import utc_now
from numbergoup.service.hub import Hub
from numbergoup.storage.ledger import LedgerStore


class RewardService:
    """Keeps the one-off rewards earned, and adds them up."""

    def __init__(self, hub: Hub) -> None:
        """Work with ``hub``'s database."""
        self._store = LedgerStore(hub.database)

    def paid(self) -> list[Reward]:
        """Return every reward paid, each key once, in the order they were earned."""
        entries = sorted(
            (entry for entry in self._store.entries(GAME) if entry.action == REWARD),
            key=lambda entry: entry.order,
        )
        found = (Reward.from_data(entry.data) for entry in entries)
        return unique(reward for reward in found if reward is not None)

    def pay(self, rewards: Iterable[Reward]) -> tuple[int, int]:
        """Keep the ``rewards`` not paid before; return the XP and coin they pay."""
        done = {reward.key for reward in self.paid()}
        xp = coin = 0
        for reward in unique(rewards):
            if reward.key in done:
                continue
            self._store.add(GAME, REWARD, utc_now(), reward.data())
            xp, coin = xp + reward.xp, coin + reward.coin
        return xp, coin

    def totals(self) -> tuple[int, int]:
        """Return the XP and coin every reward has paid."""
        paid = self.paid()
        return sum(reward.xp for reward in paid), sum(reward.coin for reward in paid)
