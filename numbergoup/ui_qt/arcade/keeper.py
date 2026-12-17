"""The open profile, as a game's page sees it: arcadeshell's ``GameHost`` over the book.

The page (arcadeshell's) runs the game; this keeps what lasts: the variant last
picked for each game (a setting), the records to beat (from every device that's
synced), the finished games
(:meth:`~numbergoup.service.arcade.ArcadeService.finish`) and the prize boxes
they earn, each announced. The player a game is made for is its stat's level
and what's worn in it. A spec's game is its cabinet's (``spec.key``).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from recordkit.board import Board

from numbergoup.games.arcade.player import Player
from numbergoup.service.arcade import variant_setting
from numbergoup.shelf import cabinet_of, practice_text
from numbergoup.wording.arcade import finished_text
from numbergoup.wording.prizes import box_text

if TYPE_CHECKING:
    from arcadekit.core import ArcadeGame
    from arcadeshell.spec import GameSpec
    from sketchkit.palette import Palette

    from numbergoup.ui_qt.host import ArcadeHost


class BookKeeper:
    """What a game's page keeps, kept in the open profile; ``boxes`` hears of a new box."""

    def __init__(self, host: ArcadeHost, boxes: Callable[[], None]) -> None:
        """Keep the games' records in ``host``'s book."""
        self.host = host
        self._boxes = boxes

    @property
    def colours(self) -> Palette:
        """The app's colours."""
        return self.host.colours

    def player(self, spec: GameSpec[Any]) -> Player:
        """Return the character's level, what's worn and what's won in the game (if readable)."""
        book, cabinet = self.host.book, cabinet_of(spec)
        level = self.host.call(book.arcade.level) or 1
        collection = self.host.call(book.prizes.collection)
        worn = collection.worn_in(cabinet) if collection is not None else {}
        scores = self.host.call(book.arcade.scores)
        wins = scores.wins_by_variant(cabinet) if scores is not None else {}
        return Player(level, worn, wins)

    def variant(self, spec: GameSpec[Any]) -> str:
        """Return the variant last picked for the game (``""``: none yet)."""
        return str(self.host.book.setting(variant_setting(cabinet_of(spec)), ""))

    def remember_variant(self, spec: GameSpec[Any], variant: str) -> None:
        """Remember ``variant`` for the game."""
        self.host.call(self.host.book.set_setting, variant_setting(cabinet_of(spec)), variant)

    def records(self, spec: GameSpec[Any], variant: str) -> Board:
        """Return the game's top 10 at ``variant``, from every synced game (none: unreadable)."""
        scores = self.host.call(self.host.book.arcade.scores)
        if scores is None:
            return Board(spec.ranking)
        return scores.board(cabinet_of(spec), variant, spec.ranking)

    def finished(self, spec: GameSpec[Any], game: ArcadeGame, variant: str) -> str:
        """Note a finished game; return what to say about it (a new record, say)."""
        practice = practice_text(spec, variant, won=game.won)
        if practice is not None:
            return practice
        arcade, cabinet = self.host.book.arcade, cabinet_of(spec)
        done = self.host.call(
            lambda: arcade.finish(cabinet, game.score, variant, game.seconds, won=game.won)
        )
        return finished_text(done) if done is not None else ""

    def prize_earned(self, spec: GameSpec[Any]) -> str | None:
        """Note a prize box earned; return what to say (``None``: it couldn't be noted)."""
        cabinet = cabinet_of(spec)
        waiting = self.host.call(self.host.book.prizes.earn_box, cabinet)
        if waiting is None:
            return None
        self._boxes()
        return box_text(cabinet, waiting)

    def say(self, message: str) -> None:
        """Show ``message`` in the status bar."""
        self.host.say(message)
