"""The Observatory: what its page shows, and charting the constellations traced there.

The Observatory is open from the start (a room of the Taproom). Constellations
are traced in the UI with :class:`numbergoup.games.observatory.Tracing`; a
finished one is charted here (one a night), and its blessing raises the
Taproom's takings (see :class:`~numbergoup.service.taproom.TaproomService`).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from numbergoup.domain.errors import UserError
from numbergoup.domain.skills import Skill
from numbergoup.games import observatory as rules
from numbergoup.games.ledger import utc_now
from numbergoup.games.observatory import Constellation, Observatory, Tracing
from numbergoup.service.hub import TOPIC_TAPROOM, Hub
from numbergoup.service.progress import ProgressService
from numbergoup.storage.ledger import LedgerStore

NOT_DONE = "Some of its lines are still to be drawn."


@dataclass(frozen=True)
class ConstellationState:
    """A constellation in the sky: charted or not, and why it can't be traced (if so)."""

    constellation: Constellation
    charted: bool
    hidden: str | None  # why it can't be seen yet (None once Spirit reveals it)


@dataclass(frozen=True)
class ObservatoryState:
    """Everything the Observatory shows at one moment."""

    spirit_level: int
    charted_tonight: bool  # tonight's constellation is charted: tracing now is for the calm
    constellations: tuple[ConstellationState, ...]

    @property
    def charted(self) -> int:
        """Return how many constellations are in the star chart."""
        return sum(1 for state in self.constellations if state.charted)


class ObservatoryService:
    """The Observatory's star chart."""

    def __init__(
        self, hub: Hub, progress: ProgressService, now: Callable[[], datetime] = utc_now
    ) -> None:
        """Work with ``hub``'s database; ``now`` supplies the time (UTC)."""
        self._hub = hub
        self._progress = progress
        self._now = now
        self._store = LedgerStore(hub.database)

    def observatory(self) -> Observatory:
        """Return the Observatory as its ledger makes it."""
        return rules.build(self._store.entries(rules.GAME))

    def _spirit(self) -> int:
        return self._progress.skills()[Skill.SPIRIT].level

    def _today(self) -> datetime:
        return self._now().astimezone()

    def state(self) -> ObservatoryState:
        """Return everything the Observatory shows now."""
        spirit = self._spirit()
        observatory = self.observatory()
        return ObservatoryState(
            spirit_level=spirit,
            charted_tonight=observatory.charted_on(self._today().date()) >= rules.CHARTS_A_NIGHT,
            constellations=tuple(
                ConstellationState(
                    constellation,
                    constellation in observatory.charted,
                    None
                    if spirit >= constellation.spirit
                    else f"Shows at Spirit level {constellation.spirit}.",
                )
                for constellation in Constellation
            ),
        )

    def trace(self, constellation: Constellation) -> Tracing:
        """Start tracing ``constellation`` (``UserError`` if it can't be seen yet)."""
        if self._spirit() < constellation.spirit:
            raise UserError(f"{constellation.label} shows at Spirit level {constellation.spirit}.")
        return Tracing(constellation)

    def chart(self, tracing: Tracing) -> Constellation:
        """Add a finished tracing to the star chart and return its constellation.

        Raises ``UserError`` if it can't be added.
        """
        if not tracing.done:
            raise UserError(NOT_DONE)
        reason = rules.why_not_chart(
            self.observatory(), tracing.constellation, self._spirit(), self._today().date()
        )
        if reason is not None:
            raise UserError(reason)
        data = {"constellation": tracing.constellation.key}
        self._store.add(rules.GAME, rules.CHART, self._now(), data)
        self._hub.notify(TOPIC_TAPROOM)
        return tracing.constellation
