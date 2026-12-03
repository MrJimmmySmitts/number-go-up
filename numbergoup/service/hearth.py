"""The hearth fire: what its page shows, and stoking it.

The hearth fire is open from the start (a room of the Taproom). Stoking it is
a ledger row; the warmth it makes is worked out from those rows and the time,
and goes to the Taproom's upgrades (see
:class:`~numbergoup.service.taproom.TaproomService`).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from numbergoup.domain.skills import Skill
from numbergoup.games import hearth as rules
from numbergoup.games.hearth import Hearth
from numbergoup.games.ledger import utc_now
from numbergoup.service.hub import TOPIC_TAPROOM, Hub
from numbergoup.service.progress import ProgressService
from numbergoup.service.taproom import TaproomService
from numbergoup.storage.ledger import LedgerStore


@dataclass(frozen=True)
class HearthState:
    """Everything the hearth fire shows at one moment."""

    hearth_level: int
    burn_hours: int  # how long a fresh stoke burns
    rate: float  # warmth an hour while it's lit
    burning: bool
    left: timedelta  # until it goes out (zero once it's out)
    lit_hours: float  # how long the last stoke burns (to show how full it is)
    warmth: int  # left to spend on upgrades

    @property
    def fraction(self) -> float:
        """Return how much fuel is left, 0 to 1."""
        if not self.lit_hours:
            return 0.0
        return min(self.left / timedelta(hours=self.lit_hours), 1.0)


class HearthService:
    """The hearth fire and its warmth."""

    def __init__(
        self,
        hub: Hub,
        progress: ProgressService,
        taproom_service: TaproomService,
        now: Callable[[], datetime] = utc_now,
    ) -> None:
        """Work with ``hub``'s database; ``now`` supplies the time (UTC)."""
        self._hub = hub
        self._progress = progress
        self._taproom = taproom_service
        self._now = now
        self._store = LedgerStore(hub.database)

    def hearth(self) -> Hearth:
        """Return the hearth fire as its ledger makes it."""
        return rules.build(self._store.entries(rules.GAME))

    def _level(self) -> int:
        return self._progress.skills()[Skill.HEARTH].level

    def state(self) -> HearthState:
        """Return everything the hearth fire shows now."""
        level = self._level()
        hearth = self.hearth()
        now = self._now()
        last = hearth.last
        return HearthState(
            hearth_level=level,
            burn_hours=rules.burn_hours(level),
            rate=rules.warmth_rate(level),
            burning=hearth.burning(now),
            left=hearth.left(now),
            lit_hours=last.hours if last is not None else 0.0,
            warmth=self._taproom.warmth(),
        )

    def stoke(self) -> timedelta:
        """Top the fire up; return how long it now burns."""
        level = self._level()
        hours = rules.burn_hours(level)
        data = {"hours": hours, "rate": rules.warmth_rate(level)}
        self._store.add(rules.GAME, rules.STOKE, self._now(), data)
        self._hub.notify(TOPIC_TAPROOM)
        return timedelta(hours=hours)
