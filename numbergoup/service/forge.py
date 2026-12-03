"""The Forge: what its page shows, and keeping the pieces made there.

The Forge opens once its room is built in the Taproom. The rounds themselves
are played in the UI with :class:`numbergoup.games.forge.Round`; a finished
piece is kept here, up to the day's limit, and its fittings go to the
Taproom's upgrades (see :class:`~numbergoup.service.taproom.TaproomService`).
"""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from numbergoup.domain.errors import UserError
from numbergoup.domain.skills import Skill
from numbergoup.games import forge as rules
from numbergoup.games import taproom
from numbergoup.games.forge import Forge, Metal, Quality, Round
from numbergoup.games.ledger import utc_now
from numbergoup.service.hub import TOPIC_TAPROOM, Hub
from numbergoup.service.progress import ProgressService
from numbergoup.service.taproom import TaproomService
from numbergoup.storage.ledger import LedgerStore

NOT_BUILT = "Build the Forge in the Taproom first."


@dataclass(frozen=True)
class MetalState:
    """A metal, and why it can't be worked yet (``None`` if it can)."""

    metal: Metal
    reason: str | None


@dataclass(frozen=True)
class ForgeState:
    """Everything the Forge shows at one moment."""

    built: bool
    might_level: int
    band_width: float  # the band's share of the anvil
    made_today: int
    daily_pieces: int  # how many are kept a day
    fittings: int  # left to spend on upgrades
    metals: tuple[MetalState, ...]

    @property
    def practice(self) -> bool:
        """Return whether today's pieces are all made (rounds now are practice)."""
        return self.made_today >= self.daily_pieces


class ForgeService:
    """The Forge's pieces and fittings."""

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

    def forge(self) -> Forge:
        """Return the Forge as its ledger makes it."""
        return rules.build(self._store.entries(rules.GAME))

    def built(self) -> bool:
        """Return whether the Forge's room has been built."""
        return taproom.Room.FORGE in taproom.build(self._store.entries(taproom.GAME)).rooms

    def _might(self) -> int:
        return self._progress.skills()[Skill.MIGHT].level

    def _today(self) -> datetime:
        return self._now().astimezone()

    def state(self) -> ForgeState:
        """Return everything the Forge shows now."""
        might = self._might()
        return ForgeState(
            built=self.built(),
            might_level=might,
            band_width=rules.band_width(might),
            made_today=self.forge().made_on(self._today().date()),
            daily_pieces=rules.daily_pieces(might),
            fittings=self._taproom.fittings(),
            metals=tuple(
                MetalState(
                    metal,
                    None if might >= metal.might else f"Needs Might level {metal.might}.",
                )
                for metal in Metal
            ),
        )

    def new_round(self, metal: Metal, rng: random.Random | None = None) -> Round:
        """Start a round with ``metal`` (``UserError`` if it can't be worked yet)."""
        if not self.built():
            raise UserError(NOT_BUILT)
        might = self._might()
        if might < metal.might:
            raise UserError(f"{metal.label} needs Might level {metal.might}.")
        rng = rng or random.Random()  # noqa: S311 - where a band glows, not a secret
        return Round(metal, rules.band_width(might), rng)

    def keep(self, metal: Metal, quality: Quality) -> int:
        """Keep a finished piece; return the fittings it made (``UserError`` if it can't be kept)."""
        if not self.built():
            raise UserError(NOT_BUILT)
        reason = rules.why_not_keep(self.forge(), metal, self._might(), self._today().date())
        if reason is not None:
            raise UserError(reason)
        data = {"metal": metal.key, "quality": quality.key}
        self._store.add(rules.GAME, rules.FORGE, self._now(), data)
        self._hub.notify(TOPIC_TAPROOM)
        return rules.fittings_for(metal, quality)
