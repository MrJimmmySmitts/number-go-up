"""Finished games and best scores, from the ledger (no toolkit).

Each finished game adds a ``played`` entry to the ledger's ``arcade`` game,
with the ``cabinet`` it was played on, its ``score``, its ``variant`` (such as
a Minesweeper difficulty; empty if the game has none), how many ``seconds`` it
lasted and whether it was ``won``. Records (a top 10 at each variant: the
highest scores, or the fastest wins) are worked out from those, never stored,
so two synced devices agree on them.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from recordkit.board import Board
from recordkit.entry import Entry as Record  # (Entry here is the ledger's)
from recordkit.ranking import Ranking

from numbergoup.games.arcade.variants import CLASSIC
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.ledger import Entry

GAME = "arcade"
PLAYED = "played"
FIRST_VARIANT = {
    Cabinet.SNAKE: CLASSIC,
    Cabinet.BRICKS: CLASSIC,
    Cabinet.PINBALL: CLASSIC,
    Cabinet.STORE: CLASSIC,
}
"""For a game given variants after it was first played: the variant its earlier games
(noted with none) count as."""


def variant_of(cabinet: Cabinet, variant: str) -> str:
    """Return the variant ``variant`` means on ``cabinet`` (none: its classic, if it has one)."""
    return FIRST_VARIANT.get(cabinet, "") if variant == "" else variant


@dataclass(frozen=True)
class Played:
    """One finished game."""

    cabinet: Cabinet
    variant: str
    score: int
    seconds: float
    at: datetime
    won: bool = False


def played_data(
    cabinet: Cabinet, score: int, variant: str = "", seconds: float = 0.0, *, won: bool = False
) -> dict[str, Any]:
    """Return a ``played`` entry's data."""
    return {
        "cabinet": cabinet.key,
        "variant": variant,
        "score": max(int(score), 0),
        "seconds": round(max(seconds, 0.0), 1),
        "won": won,
    }


def _read(entry: Entry) -> Played | None:
    cabinet = Cabinet.from_key(entry.data.get("cabinet"))
    score = entry.data.get("score")
    if entry.action != PLAYED or cabinet is None or not isinstance(score, int) or score < 0:
        return None
    variant = entry.data.get("variant", "")
    seconds = entry.data.get("seconds", 0)
    return Played(
        cabinet,
        variant_of(cabinet, variant if isinstance(variant, str) else ""),
        score,
        float(seconds) if isinstance(seconds, int | float) and seconds >= 0 else 0.0,
        entry.at,
        entry.data.get("won") is True,
    )


@dataclass(frozen=True)
class Scores:
    """Every finished game, oldest first."""

    played: tuple[Played, ...] = field(default=())

    def of(self, cabinet: Cabinet, variant: str | None = None) -> list[Played]:
        """Return the games played on ``cabinet`` (just ``variant``'s, if given)."""
        return [
            p
            for p in self.played
            if p.cabinet is cabinet
            and (variant is None or p.variant == variant_of(cabinet, variant))
        ]

    def best(self, cabinet: Cabinet, variant: str | None = None) -> int:
        """Return the best score on ``cabinet`` (just ``variant``'s, if given); 0 if unplayed."""
        return max((p.score for p in self.of(cabinet, variant)), default=0)

    def fastest(self, cabinet: Cabinet, variant: str | None = None) -> float | None:
        """Return the fastest win on ``cabinet`` (at ``variant``, if given), or ``None``."""
        return min((p.seconds for p in self.of(cabinet, variant) if p.won), default=None)

    def board(self, cabinet: Cabinet, variant: str, ranking: Ranking) -> Board:
        """Return the top 10 games on ``cabinet`` at ``variant``, ranked by ``ranking``."""
        games = self.of(cabinet, variant)
        return Board.of((Record(p.score, p.seconds, won=p.won, at=p.at) for p in games), ranking)

    def wins_by_variant(self, cabinet: Cabinet) -> dict[str, int]:
        """Return how many games on ``cabinet`` were won at each variant (one never won: none)."""
        return dict(Counter(p.variant for p in self.of(cabinet) if p.won))

    def wins(self, cabinet: Cabinet) -> int:
        """Return how many games on ``cabinet`` were won."""
        return sum(1 for p in self.of(cabinet) if p.won)

    def plays(self, cabinet: Cabinet) -> int:
        """Return how many games have been finished on ``cabinet``."""
        return len(self.of(cabinet))


def build(entries: Iterable[Entry]) -> Scores:
    """Work out the scores from the ledger's ``entries`` (any order, any device)."""
    ordered = sorted((e for e in entries if e.game == GAME), key=lambda e: e.order)
    return Scores(tuple(p for e in ordered if (p := _read(e)) is not None))
