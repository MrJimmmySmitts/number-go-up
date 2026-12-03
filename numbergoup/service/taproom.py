"""The Taproom and coin: what the UI shows, and collecting and building.

Coin is earned by finishing tasks (:mod:`numbergoup.games.coin`) and from the
Taproom's takings, and spent on rooms (:mod:`numbergoup.games.taproom`). The
balance is never stored: it's worked out from the logs and the ledger, so
synced devices agree on it.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from numbergoup.domain.errors import UserError
from numbergoup.domain.skills import Skill
from numbergoup.games import garden
from numbergoup.games.coin import task_coin
from numbergoup.games.ledger import utc_now
from numbergoup.games.taproom import (
    BUY,
    CAP_HOURS,
    COLLECT,
    FOUND,
    GAME,
    Room,
    Taproom,
    Tier,
    build,
    room_space,
    takings_rate,
    tier_for,
    why_not_buy,
)
from numbergoup.service.hub import TOPIC_TAPROOM, Hub
from numbergoup.service.progress import ProgressService
from numbergoup.storage.ledger import LedgerStore


@dataclass(frozen=True)
class RoomState:
    """One room as the Taproom page shows it."""

    room: Room
    built: bool
    reason: str | None  # why it can't be bought now (None if it can, or it's built)


@dataclass(frozen=True)
class TaproomState:
    """Everything the Taproom shows at one moment."""

    coin: int
    tier: Tier
    character_level: int
    rate: float  # coin an hour (with the kitchen's boost)
    kitchen_bonus: float  # how much the Garden's harvests raise it (0.25 is a quarter)
    waiting: int  # takings ready to collect
    cap: int  # the most that can wait
    full_in: timedelta  # until the takings stop filling (zero when full)
    rooms: tuple[RoomState, ...]
    space: int  # rooms the Tavern has space for
    hearth_level: int

    @property
    def built(self) -> int:
        """Return how many rooms are built."""
        return sum(1 for state in self.rooms if state.built)

    @property
    def fraction(self) -> float:
        """Return how full the takings are, 0 to 1."""
        return min(self.waiting / self.cap, 1.0) if self.cap else 0.0


class TaproomService:
    """Coin, takings and rooms."""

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

    def _levels(self) -> tuple[int, int]:
        """Return the character level and the Hearth level."""
        return self._progress.character().level, self._progress.skills()[Skill.HEARTH].level

    def coin(self, taproom: Taproom | None = None) -> int:
        """Return the coin to spend now."""
        taproom = taproom or self._taproom()
        return task_coin(self._store.tasks_done()) + taproom.collected - taproom.spent

    def state(self) -> TaproomState:
        """Return everything the Taproom shows now."""
        taproom = self._taproom()
        now = self._now()
        character_level, hearth_level = self._levels()
        tier = tier_for(character_level)
        kitchen = garden.build(self._store.entries(garden.GAME)).kitchen_bonus(now)
        rate = takings_rate(len(taproom.rooms), tier) * (1 + kitchen)
        coin = self.coin(taproom)
        full_at = taproom.full_at()
        rooms = tuple(
            RoomState(
                room,
                room in taproom.rooms,
                None if room in taproom.rooms else why_not_buy(taproom, room, coin, hearth_level),
            )
            for room in Room
        )
        return TaproomState(
            coin=coin,
            tier=tier,
            character_level=character_level,
            rate=rate,
            kitchen_bonus=kitchen,
            waiting=taproom.waiting(now, rate),
            cap=int(CAP_HOURS * rate),
            full_in=max(full_at - now, timedelta(0)) if full_at else timedelta(0),
            rooms=rooms,
            space=room_space(hearth_level),
            hearth_level=hearth_level,
        )

    def collect(self) -> int:
        """Collect the takings waiting; return how much (0 if there were none)."""
        state = self.state()
        if state.waiting <= 0:
            return 0
        self._store.add(GAME, COLLECT, self._now(), {"rate": state.rate})
        self._hub.notify(TOPIC_TAPROOM)
        return state.waiting

    def buy(self, room: Room) -> None:
        """Build ``room``, paying its price (``UserError`` if it can't be built now)."""
        taproom = self._taproom()
        reason = why_not_buy(taproom, room, self.coin(taproom), self._levels()[1])
        if reason is not None:
            raise UserError(reason)
        self._store.add(GAME, BUY, self._now(), {"room": room.key, "price": room.price})
        self._hub.notify(TOPIC_TAPROOM)
