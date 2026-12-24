"""The open profile, as a game's page sees it: arcadeshell's ``GameHost`` over the book.

The page (arcadeshell's) runs the game; this keeps what lasts: the variant last
picked for each game (a setting), the records to beat (from every device that's
synced), the finished games
(:meth:`~numbergoup.service.arcade.ArcadeService.finish`) and the prize boxes
they earn, each announced. The player a game is made for is its stat's level
and what's worn in it. A spec's game is its cabinet's (``spec.key``).

Magical Locks' player is an arcanist, who brings their Vaults of the Ancients
(:class:`~numbergoup.shelf.vaults.KeptVaults`, kept in the profile on this
computer), and the relics found in them (from every device), and what they've unlocked in
The Hourglass (:class:`~numbergoup.service.glass.GlassService`).
"""

from __future__ import annotations

from collections.abc import Callable, Collection
from typing import TYPE_CHECKING, Any

from fortuneteller.embed import Teller
from magicallocks.embed import Arcanist, Glass, GlassKeeper
from recordkit.board import Board

from numbergoup.games.arcade.player import Player
from numbergoup.games.cabinets import Cabinet
from numbergoup.service.arcade import variant_setting
from numbergoup.shelf import cabinet_of, practice_text
from numbergoup.shelf.fortune import BACK_SETTING, teller_of
from numbergoup.shelf.locks_controls import CONTROLS_SETTING, LocksControls, controls_named
from numbergoup.shelf.mines import opens_next
from numbergoup.shelf.vaults import KeptVaults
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
        self.vaults = KeptVaults(BookVaults(host), host.say)
        self.glass = GlassKeeper(BookGlass(host))

    @property
    def colours(self) -> Palette:
        """The app's colours."""
        return self.host.colours

    def player(self, spec: GameSpec[Any]) -> Player | Arcanist | Teller:
        """Return the character's level, what's worn in the game (if readable).

        Magical Locks' is an arcanist: where their vaults are kept, and their controls.
        The Fortune Teller's is a teller: the card back they picked, kept on this computer.
        """
        book, cabinet = self.host.book, cabinet_of(spec)
        if cabinet is Cabinet.MINES:
            return Arcanist(self.vaults, self.glass, self.controls.used(touch=False))
        level = self.host.call(book.arcade.level) or 1
        if cabinet is Cabinet.FORTUNE:
            back = book.setting(BACK_SETTING, "")
            return teller_of(level, back, self._keep_back)
        collection = self.host.call(book.prizes.collection)
        worn = collection.worn_in(cabinet) if collection is not None else {}
        return Player(level, worn)

    def _keep_back(self, key: str) -> None:
        """Keep the card back ``key`` as The Fortune Teller's on this computer."""
        self.host.call(self.host.book.set_setting, BACK_SETTING, key)

    @property
    def controls(self) -> LocksControls:
        """The controls Magical Locks is played with on this computer."""
        return controls_named(self.host.book.setting(CONTROLS_SETTING, ""))

    def relics(self) -> Collection[str]:
        """Return the relics found in Magical Locks' vaults, on every device (none: unreadable)."""
        return self.host.call(self.host.book.vaults.relics) or []

    def variant(self, spec: GameSpec[Any]) -> str:
        """Return the variant last picked for the game (``""``: none yet)."""
        return str(self.host.book.setting(variant_setting(cabinet_of(spec)), ""))

    def remember_variant(self, spec: GameSpec[Any], variant: str) -> None:
        """Remember ``variant`` for the game (:func:`~numbergoup.shelf.mines.opens_next`)."""
        if cabinet_of(spec) is Cabinet.MINES:
            variant = opens_next(variant, self.variant(spec))
        self.host.call(self.host.book.set_setting, variant_setting(cabinet_of(spec)), variant)

    def records(self, spec: GameSpec[Any], variant: str) -> Board:
        """Return the game's top 10 at ``variant``, from every synced game (none: unreadable)."""
        scores = self.host.call(self.host.book.arcade.scores)
        if scores is None:
            return Board(spec.ranking)
        return scores.board(cabinet_of(spec), variant, spec.ranking)

    def finished(self, spec: GameSpec[Any], game: ArcadeGame, variant: str) -> str:
        """Note a finished game; return what to say about it (a new record, say)."""
        practice = practice_text(spec, variant, game)
        if practice is not None:
            if game.won:
                self.remember_variant(spec, variant)  # (a lesson learnt: on to The Vault)
            self.glass.settle()  # (a run pays its shards)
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


class BookGlass:
    """The profile's shards and crystals, as Magical Locks' ``GlassKeeper`` reaches them here.

    A problem is shown (by ``host``) and comes to nothing: nothing earned or bought.
    """

    def __init__(self, host: ArcadeHost) -> None:
        """Reach them in ``host``'s book."""
        self.host = host

    def glass(self) -> Glass:
        """Return the shards and crystals (none: unreadable)."""
        return self.host.call(self.host.book.glass.glass) or Glass()

    def earn(self, shards: int) -> bool:
        """Note ``shards`` earned; return whether they were."""
        return self.host.call(self.host.book.glass.earn, shards) is not None

    def fill(self, key: str, shards: int) -> bool:
        """Pour ``shards`` into the unlock ``key``'s crystals; return whether any went in."""
        return bool(self.host.call(self.host.book.glass.fill, key, shards))


class BookVaults:
    """The profile's vaults, as :class:`~numbergoup.shelf.vaults.KeptVaults` reaches them here.

    A problem is shown (by ``host``) and comes to nothing: no vault read, nothing kept.
    """

    def __init__(self, host: ArcadeHost) -> None:
        """Reach the vaults in ``host``'s book."""
        self.host = host

    def form(self, mode: str) -> str | None:
        """Return the JSON of ``mode``'s vault in play (``None``: none, or unreadable)."""
        vaults = self.host.book.vaults
        found = self.host.call(lambda: (vaults.form(mode),))  # (a call giving None gives True)
        return found[0] if found is not None else None

    def keep(self, mode: str, form: str) -> None:
        """Keep ``form`` as ``mode``'s vault in play."""
        self.host.call(self.host.book.vaults.keep, mode, form)

    def drop(self, mode: str) -> None:
        """Let ``mode``'s vault go."""
        self.host.call(self.host.book.vaults.drop, mode)

    def note_relics(self, keys: Collection[str]) -> list[str]:
        """Note the relics in ``keys`` not noted before; return them."""
        return self.host.call(self.host.book.vaults.note_relics, keys) or []
