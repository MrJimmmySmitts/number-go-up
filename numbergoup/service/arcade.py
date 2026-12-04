"""The Tavern's games: noting each finished game, and the best scores.

Games don't pay into the Taproom or use the stats yet: that link comes once the
stats are reworked (see ``docs/tavern-games.md``). The scores are kept in the
ledger (:mod:`numbergoup.games.arcade.scores`), so they sync.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from numbergoup.games.arcade.scores import GAME, PLAYED, Scores, build, played_data
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.ledger import utc_now
from numbergoup.service.hub import TOPIC_ARCADE, Hub
from numbergoup.storage.ledger import LedgerStore


@dataclass(frozen=True)
class Finished:
    """A game just finished: its score, and the best before it."""

    score: int
    best_before: int

    @property
    def new_best(self) -> bool:
        """Return whether it beat the best (a first game that scored counts)."""
        return self.score > self.best_before


class ArcadeService:
    """Finished games and best scores."""

    def __init__(self, hub: Hub, now: Callable[[], datetime] = utc_now) -> None:
        """Work with ``hub``'s database; ``now`` supplies the time (UTC)."""
        self._hub = hub
        self._now = now
        self._store = LedgerStore(hub.database)

    def scores(self) -> Scores:
        """Return every finished game."""
        return build(self._store.entries(GAME))

    def best(self, cabinet: Cabinet, variant: str = "") -> int:
        """Return the best score on ``cabinet`` at ``variant`` (0 before the first game)."""
        return self.scores().best(cabinet, variant)

    def finish(
        self, cabinet: Cabinet, score: int, variant: str = "", seconds: float = 0.0
    ) -> Finished:
        """Note a finished game; return its score and the best before it."""
        before = self.best(cabinet, variant)
        data = played_data(cabinet, score, variant, seconds)
        self._store.add(GAME, PLAYED, self._now(), data)
        self._hub.notify(TOPIC_ARCADE)
        return Finished(data["score"], before)
