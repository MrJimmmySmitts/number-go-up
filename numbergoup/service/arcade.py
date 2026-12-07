"""The Town Square's games: noting each finished game, the best scores, and the level.

A game is made with the character's level (:meth:`ArcadeService.level`): Snake's
open world takes the snake's stats from it, and the Forge its smith's strength.
Games don't pay coin (see ``docs/town-square.md``). The scores are kept in the ledger
(:mod:`numbergoup.games.arcade.scores`), so they sync.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from numbergoup.domain.progress import CHARACTER_XP_SCALE, progress_for
from numbergoup.games.arcade.scores import GAME, PLAYED, Scores, build, played_data
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.ledger import utc_now
from numbergoup.service.hub import TOPIC_ARCADE, Hub
from numbergoup.storage.ledger import LedgerStore
from numbergoup.storage.logs import LogStore


@dataclass(frozen=True)
class Finished:
    """A game just finished, and the records before it."""

    cabinet: Cabinet
    score: int
    seconds: float
    won: bool
    best_before: int  # the highest score
    fastest_before: float | None  # the fastest win (for a game against the clock)

    @property
    def new_best(self) -> bool:
        """Return whether it set a record (a first game that scored, or a first win, counts).

        Against the clock that's a win faster than any before; otherwise a higher score.
        """
        if self.cabinet.timed:
            return self.won and (self.fastest_before is None or self.seconds < self.fastest_before)
        return self.score > self.best_before


def variant_setting(cabinet: Cabinet) -> str:
    """Return the setting that remembers the variant (such as a difficulty) last picked."""
    return f"arcade.{cabinet.key}.variant"


class ArcadeService:
    """Finished games and best scores."""

    def __init__(self, hub: Hub, now: Callable[[], datetime] = utc_now) -> None:
        """Work with ``hub``'s database; ``now`` supplies the time (UTC)."""
        self._hub = hub
        self._now = now
        self._store = LedgerStore(hub.database)
        self._logs = LogStore(hub.database)

    def level(self) -> int:
        """Return the character's level, from the XP earned, that every game is made with."""
        return progress_for(sum(self._logs.skill_xp().values()), CHARACTER_XP_SCALE).level

    def scores(self) -> Scores:
        """Return every finished game."""
        return build(self._store.entries(GAME))

    def fastest(self, cabinet: Cabinet, variant: str = "") -> float | None:
        """Return the fastest win on ``cabinet`` at ``variant`` (``None`` before the first)."""
        return self.scores().fastest(cabinet, variant)

    def best(self, cabinet: Cabinet, variant: str = "") -> int:
        """Return the best score on ``cabinet`` at ``variant`` (0 before the first game)."""
        return self.scores().best(cabinet, variant)

    def finish(
        self,
        cabinet: Cabinet,
        score: int,
        variant: str = "",
        seconds: float = 0.0,
        *,
        won: bool = False,
    ) -> Finished:
        """Note a finished game; return it with the records before it."""
        scores = self.scores()
        data = played_data(cabinet, score, variant, seconds, won=won)
        self._store.add(GAME, PLAYED, self._now(), data)
        self._hub.notify(TOPIC_ARCADE)
        return Finished(
            cabinet,
            data["score"],
            data["seconds"],
            won,
            scores.best(cabinet, variant),
            scores.fastest(cabinet, variant),
        )
