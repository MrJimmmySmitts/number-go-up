"""The Taproom and coin: what the UI shows, and collecting and upgrading.

Coin is earned by finishing tasks (:mod:`numbergoup.games.coin`) and from the
Taproom's takings (:mod:`numbergoup.games.taproom`), and spent on upgrades
(:mod:`numbergoup.games.upgrades`), which also cost the Forge's fittings
(:mod:`numbergoup.games.forge`), the Library's blueprints
(:mod:`numbergoup.games.library`), the Adventurers' board's trophies
(:mod:`numbergoup.games.adventurers`) and the hearth fire's warmth
(:mod:`numbergoup.games.hearth`). The Observatory's constellations bless the
takings (:mod:`numbergoup.games.observatory`). The balance is never stored: it's
worked out from the logs and the ledger, so synced devices agree on it.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from numbergoup.domain.errors import UserError
from numbergoup.games import adventurers, forge, garden, hearth, library, observatory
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
    rate: float  # coin an hour (with the kitchen's boost)
    kitchen_bonus: float  # how much the Garden's harvests raise it (0.25 is a quarter)
    blessing_rate: float  # coin an hour the charted constellations add (before the tier)
    blessing_hours: int  # hours they add to the cap
    waiting: int  # takings ready to collect
    cap: int  # the most that can wait
    cap_hours: int  # how many hours' takings that is
    full_in: timedelta  # until the takings stop filling (zero when full)
    fittings: int  # from the Forge, to spend on upgrades
    blueprints: int  # from the Library, to spend on upgrades
    trophies: int  # from the Adventurers' board, to spend on upgrades
    warmth: int  # from the hearth fire, to spend on upgrades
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

    def fittings(self, taproom: Taproom | None = None) -> int:
        """Return the Forge's fittings left to spend."""
        taproom = taproom or self._taproom()
        made = forge.build(self._store.entries(forge.GAME)).fittings_made
        return made - taproom.fittings_spent

    def blueprints(self, taproom: Taproom | None = None) -> int:
        """Return the Library's blueprints left to spend."""
        taproom = taproom or self._taproom()
        made = library.build(self._store.entries(library.GAME)).blueprints_made
        return made - taproom.blueprints_spent

    def trophies(self, taproom: Taproom | None = None) -> int:
        """Return the Adventurers' board's trophies left to spend."""
        taproom = taproom or self._taproom()
        made = adventurers.build(self._store.entries(adventurers.GAME)).trophies_made
        return made - taproom.trophies_spent

    def warmth(self, taproom: Taproom | None = None) -> int:
        """Return the hearth fire's warmth left to spend."""
        taproom = taproom or self._taproom()
        made = hearth.build(self._store.entries(hearth.GAME)).warmth_made(self._now())
        return made - taproom.warmth_spent

    def state(self) -> TaproomState:
        """Return everything the Taproom shows now."""
        taproom = self._taproom()
        now = self._now()
        character_level = self._progress.character().level
        tier = tier_for(character_level)
        kitchen = garden.build(self._store.entries(garden.GAME)).kitchen_bonus(now)
        stars = observatory.build(self._store.entries(observatory.GAME))
        base = takings_rate(tier, tuple(taproom.upgrades), stars.rate)
        rate = base * (1 + kitchen)
        cap_hours = taproom.cap_hours + stars.hours
        coin = self.coin(taproom)
        fittings = self.fittings(taproom)
        blueprints = self.blueprints(taproom)
        trophies = self.trophies(taproom)
        warmth = self.warmth(taproom)
        full_at = taproom.full_at(stars.hours)
        upgrades = tuple(
            UpgradeState(
                upgrade,
                upgrade in taproom.upgrades,
                None
                if upgrade in taproom.upgrades
                else why_not_upgrade(
                    upgrade,
                    taproom.upgrades,
                    coin,
                    fittings,
                    blueprints=blueprints,
                    trophies=trophies,
                    warmth=warmth,
                ),
            )
            for upgrade in Upgrade
        )
        return TaproomState(
            coin=coin,
            tier=tier,
            character_level=character_level,
            rate=rate,
            kitchen_bonus=kitchen,
            blessing_rate=stars.rate,
            blessing_hours=stars.hours,
            waiting=taproom.waiting(now, rate, stars.hours),
            cap=int(cap_hours * rate),
            cap_hours=cap_hours,
            full_in=max(full_at - now, timedelta(0)) if full_at else timedelta(0),
            fittings=fittings,
            blueprints=blueprints,
            trophies=trophies,
            warmth=warmth,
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
        """Buy ``upgrade`` with coin and materials (``UserError`` if it can't be)."""
        taproom = self._taproom()
        coin, fittings = self.coin(taproom), self.fittings(taproom)
        reason = why_not_upgrade(
            upgrade,
            taproom.upgrades,
            coin,
            fittings,
            blueprints=self.blueprints(taproom),
            trophies=self.trophies(taproom),
            warmth=self.warmth(taproom),
        )
        if reason is not None:
            raise UserError(reason)
        data = {
            "upgrade": upgrade.key,
            "price": upgrade.price,
            "fittings": upgrade.fittings,
            "blueprints": upgrade.blueprints,
            "trophies": upgrade.trophies,
            "warmth": upgrade.warmth,
        }
        self._store.add(GAME, UPGRADE, self._now(), data)
        self._hub.notify(TOPIC_TAPROOM)
