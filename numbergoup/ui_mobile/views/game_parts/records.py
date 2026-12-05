"""A phone game's records: the best score or time, the variant, the stat's level, a game.

:class:`GameRecords` is the part of the game screen that reads the record to
beat (from every device that's synced), remembers the variant last picked (such
as a difficulty), reads the level of the game's stat (a game is made with it),
and notes a finished game, which then syncs like everything else.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from numbergoup.ui_mobile.views.game_parts.state import GameState
from numbergoup.wording.arcade import clock_text, finished_text


class GameRecords(GameState):
    """A game screen's records and variants (a part of it)."""

    if TYPE_CHECKING:  # what it uses from the screen's other parts

        def new_game(self, variant: str | None = None) -> None:
            """Start again (the screen itself)."""

    def record_text(self) -> str:
        """Return the record to beat: the best score, or the fastest win (a dash before one)."""
        if self.spec.cabinet.timed:
            return clock_text(self.fastest) if self.fastest is not None else "–"
        return f"{max(self.best, self.play.game.score):,}"

    def pick(self, variant: str) -> None:
        """Start a new game at ``variant`` (such as a difficulty), and remember it."""
        self.host.attempt(lambda: self.host.companion.set_variant(self.spec.cabinet, variant))
        if self.variants is not None:
            self.variants.selected = [variant]
        self.new_game(variant)

    def _stat_level(self) -> int:
        """Return the level of the game's stat now (1 if it can't be read)."""
        found: list[int] = []
        companion = self.host.companion
        if self.host.attempt(lambda: found.append(companion.stat_level(self.spec.cabinet))):
            return found[0]
        return 1

    def _remembered(self) -> str:
        """Return the variant last picked for this game (at first, its first)."""
        keys = [key for key, _name in self.spec.variants]
        found: list[str] = []
        companion = self.host.companion
        if keys and self.host.attempt(
            lambda: found.append(companion.variant(self.spec.cabinet, keys))
        ):
            return found[0]
        return keys[0] if keys else ""

    def _read_best(self) -> None:
        scores: list[Any] = []
        if self.host.attempt(lambda: scores.append(self.host.companion.scores())):
            self.best = scores[0].best(self.spec.cabinet, self.play.variant)
            self.fastest = scores[0].fastest(self.spec.cabinet, self.play.variant)

    def _finished(self) -> None:
        game, variant = self.play.game, self.play.variant
        done: list[Any] = []
        finish = self.host.companion.finish_game
        if self.host.attempt(
            lambda: done.append(
                finish(self.spec.cabinet, game.score, variant, game.seconds, won=game.won)
            )
        ):
            self.host.toast(finished_text(done[0]))
            self.best = max(self.best, game.score)
            if game.won and (self.fastest is None or game.seconds < self.fastest):
                self.fastest = game.seconds
