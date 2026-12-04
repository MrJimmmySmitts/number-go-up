"""The Taproom and coin: what the UI shows, and collecting and upgrading.

Coin is earned by finishing tasks (:mod:`numbergoup.games.coin`) and from the
Taproom's takings (:mod:`numbergoup.games.taproom`), and spent on upgrades
(:mod:`numbergoup.games.upgrades`). The balance is never stored: it's worked out
from the logs and the ledger, so synced devices agree on it.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from numbergoup.domain.errors import UserError
from numbergoup.games.coin import task_coin
from numbergoup.games.ledger import utc_now
from numbergoup.games.taproom import (
    COLLECT,
    FOUND,
    GAME,
    UPGRADE,
    Taproom,
    Tier,
    build,
    takings_rate,
    tier_for,
)
from numbergoup.games.upgrades import Upgrade, why_not_upgrade
from numbergoup.service.hub import TOPIC_TAPROOM, Hub
from numbergoup.service.progress import ProgressService
from numbergoup.storage.ledger import LedgerStore


@dataclass(frozen=True)
class UpgradeState:
    """One upgrade as the Taproom page shows it."""

    upgrade: Upgrade
    bought: bool
    reason: str | None  # why it can't be bought now (None if it can, or it's bought)


@dataclass(frozen=True)
class TaproomState:
    """Everything the Taproom shows at one moment."""

    coin: int
    tier: Tier
    character_level: int
    rate: float  # coin an hour
    waiting: int  # takings ready to collect
    cap: int  # the most that can wait
    cap_hours: int  # how many hours' takings that is
    full_in: timedelta  # until the takings stop filling (zero when full)
    upgrades: tuple[UpgradeState, ...]

    @property
    def fraction(self) -> float:
        """Return how full the takings are, 0 to 1."""
        return min(self.waiting / self.cap, 1.0) if self.cap else 0.0


class TaproomService:
    """Coin, takings and upgrades."""

    def __init__(
        self, hub: Hub, progress: ProgressService, now: Callable[[], datetime] = utc_now
    ) -> None:
        """Work with ``hub``'s database; ``now`` supplies the time (UTC)."""
        self._hub = hub
        self._progress = progress
        self._now = now
        self._store = LedgerStore(hub.database)

    def _taproom(self) -> Taproom:
        taproom = build(self._store.entries(GAME))
        if taproom.founded is None:
            self._store.add(GAME, FOUND, self._now())
            taproom = build(self._store.entries(GAME))
        return taproom

    def coin(self, taproom: Taproom | None = None) -> int:
        """Return the coin to spend now."""
        taproom = taproom or self._taproom()
        return task_coin(self._store.tasks_done()) + taproom.collected - taproom.spent

    def state(self) -> TaproomState:
        """Return everything the Taproom shows now."""
        taproom = self._taproom()
        now = self._now()
        character_level = self._progress.character().level
        tier = tier_for(character_level)
        rate = takings_rate(tier, tuple(taproom.upgrades))
        coin = self.coin(taproom)
        full_at = taproom.full_at()
        upgrades = tuple(
            UpgradeState(
                upgrade,
                upgrade in taproom.upgrades,
                None
                if upgrade in taproom.upgrades
                else why_not_upgrade(upgrade, taproom.upgrades, coin),
            )
            for upgrade in Upgrade
        )
        return TaproomState(
            coin=coin,
            tier=tier,
            character_level=character_level,
            rate=rate,
            waiting=taproom.waiting(now, rate),
            cap=int(taproom.cap_hours * rate),
            cap_hours=taproom.cap_hours,
            full_in=max(full_at - now, timedelta(0)) if full_at else timedelta(0),
            upgrades=upgrades,
        )

    def collect(self) -> int:
        """Collect the takings waiting; return how much (0 if there were none)."""
        state = self.state()
        if state.waiting <= 0:
            return 0
        data = {"rate": state.rate, "hours": state.cap_hours}
        self._store.add(GAME, COLLECT, self._now(), data)
        self._hub.notify(TOPIC_TAPROOM)
        return state.waiting

    def upgrade(self, upgrade: Upgrade) -> None:
        """Buy ``upgrade`` with coin (``UserError`` if it can't be)."""
        taproom = self._taproom()
        reason = why_not_upgrade(upgrade, taproom.upgrades, self.coin(taproom))
        if reason is not None:
            raise UserError(reason)
        data = {"upgrade": upgrade.key, "price": upgrade.price}
        self._store.add(GAME, UPGRADE, self._now(), data)
        self._hub.notify(TOPIC_TAPROOM)
