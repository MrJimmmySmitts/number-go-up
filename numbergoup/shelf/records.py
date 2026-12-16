"""The Side Quest games' records for the Records section, from the ledger (no toolkit).

Each game keeps a top 10 at each variant (:meth:`~numbergoup.games.arcade.scores.Scores.board`,
recordkit's boards, the same the games show after a win or a place). Records lists the
best of each board that has a game on it, under the game's name, with how many games
were played (and won, for a game against the clock). The Greenhouse keeps no records,
so it isn't listed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from arcadeshell.spec import GameSpec, join_variant, split_variant
from recordkit.words import date_text, value_text

from numbergoup.games.arcade.scores import Scores
from numbergoup.games.cabinets import Cabinet
from numbergoup.pocket.records import Section
from numbergoup.shelf import SHELF
from numbergoup.wording.records import GAMES, NO_GAMES


@dataclass(frozen=True)
class Best:
    """One board's best game: the variant's name, its time or score, and the day."""

    variant: str
    """The variant's name, such as ``Chest · Zen`` (``""``: the game has none)."""
    value: str
    when: str


@dataclass(frozen=True)
class GameRecords:
    """A game's records: its name and icon, its bests, and how many games were played."""

    cabinet: Cabinet
    name: str
    icon: str
    plays: int
    wins: int
    timed: bool
    bests: tuple[Best, ...]

    @property
    def tally(self) -> str:
        """Return how many games were played, and won if it's against the clock."""
        played = f"{self.plays:,} played"
        return f"{played}  ·  {self.wins:,} won" if self.timed else played


def variant_name(spec: GameSpec[Any], variant: str) -> str:
    """Return how ``variant`` reads on ``spec``'s game, its mode after it, if it has modes."""
    names = dict(spec.variants)
    if not spec.modes:
        return names.get(variant, variant)
    size, mode = split_variant(variant)
    return f"{names.get(size, size)}  ·  {dict(spec.modes).get(mode, mode)}"


def _variants(spec: GameSpec[Any], played: set[str]) -> list[str]:
    """Return the variants of ``played``, in the order the game offers them."""
    sizes = [key for key, _name in spec.variants] or [""]
    modes = [key for key, _name in spec.modes] or [""]
    offered = [join_variant(size, mode) for size in sizes for mode in modes]
    return sorted(played, key=lambda v: (offered.index(v) if v in offered else len(offered), v))


def game_records(scores: Scores) -> list[GameRecords]:
    """Return the records of every game played at least once, in the Side Quests' order."""
    found = []
    for cabinet, spec in SHELF.items():
        games = scores.of(cabinet)
        if not games:
            continue
        bests = []
        for variant in _variants(spec, {game.variant for game in games}):
            best = scores.board(cabinet, variant, spec.ranking).best
            if best is not None:
                value = value_text(best, spec.ranking)
                bests.append(Best(variant_name(spec, variant), value, date_text(best.at)))
        found.append(
            GameRecords(
                cabinet,
                spec.name,
                spec.icon,
                len(games),
                scores.wins(cabinet),
                spec.timed,
                tuple(bests),
            )
        )
    return found


def game_section(scores: Scores) -> Section:
    """Return the games' records as the phone's Records screen lists them."""
    lines: list[tuple[str, str]] = []
    for game in game_records(scores):
        lines.append((f"{game.icon} {game.name}", game.tally))
        lines += [
            (
                f"{game.name}  ·  {best.variant}" if best.variant else game.name,
                f"{best.value}  ·  {best.when}",
            )
            for best in game.bests
        ]
    return Section(GAMES, tuple(lines), NO_GAMES)
