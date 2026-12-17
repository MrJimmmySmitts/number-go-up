"""A game on the phone: arcadeshell's game screen, keeping what lasts in the open profile.

The screen itself (the figures, the play area, its touches and controls, Pause,
New game and help) is arcadeshell's :class:`~arcadeshell.flet.screen.GameScreen`.
A :class:`PhoneKeeper` is the app as that screen sees it: the variant last
picked for each game, the records (a top 10 at each variant, from every
device that's synced),
the finished games and the prize boxes they earn, all noted on the phone's copy
of the profile, which then syncs like everything else. A game with prizes gets
a Prizes button beside its name, showing how many boxes wait.
"""

from __future__ import annotations

import contextlib
from typing import TYPE_CHECKING, Any

import flet as ft
from arcadeshell.flet.screen import GameScreen
from recordkit.board import Board

from numbergoup.games.arcade.player import Player
from numbergoup.games.prizes.catalogue import has_prizes
from numbergoup.shelf import cabinet_of, practice_text
from numbergoup.ui_mobile.views.prizes_view import PrizesPopup
from numbergoup.wording.arcade import finished_text
from numbergoup.wording.prizes import box_text, button_text

if TYPE_CHECKING:
    from arcadekit.core import ArcadeGame
    from arcadeshell.spec import GameSpec
    from sketchkit.palette import Palette

    from numbergoup.games.cabinets import Cabinet
    from numbergoup.games.prizes.collection import Collection
    from numbergoup.ui_mobile.views.host import ScreenHost


def game_screen(host: ScreenHost, spec: GameSpec[Any], seed: int | None = None) -> GameScreen:
    """Return a screen with a new game of ``spec`` (from ``seed``, or a random one)."""
    return GameScreen(PhoneKeeper(host), spec, seed)


class PhoneKeeper:
    """The phone app, as a game screen sees it: arcadeshell's ``FletHost``."""

    def __init__(self, host: ScreenHost) -> None:
        """Keep the games' records in ``host``'s open profile."""
        self.host = host
        self.prizes_button: ft.TextButton | None = None  # once a game with prizes asks

    @property
    def page(self) -> ft.Page:
        """The Flet page (its loop runs the game's clock)."""
        return self.host.page

    @property
    def colours(self) -> Palette:
        """The palette matching the phone's light or dark mode."""
        return self.host.colours

    def _found(self, work: Any) -> list[Any]:
        """Return ``[work()]``, or ``[]`` if it failed (the problem is shown)."""
        found: list[Any] = []
        self.host.attempt(lambda: found.append(work()))
        return found

    def player(self, spec: GameSpec[Any]) -> Player:
        """Return the game's stat's level and what's worn in it now (plain, if unreadable)."""
        cabinet = cabinet_of(spec)
        found = self._found(lambda: self.host.companion.player(cabinet))
        return found[0] if found else Player()

    def variant(self, spec: GameSpec[Any]) -> str:
        """Return the variant last picked for the game (``""``: its first)."""
        keys = [key for key, _name in spec.variants]
        cabinet = cabinet_of(spec)
        found = self._found(lambda: self.host.companion.variant(cabinet, keys)) if keys else []
        return str(found[0]) if found else ""

    def remember_variant(self, spec: GameSpec[Any], variant: str) -> None:
        """Remember ``variant`` for the game (on this phone)."""
        cabinet = cabinet_of(spec)
        self.host.attempt(lambda: self.host.companion.set_variant(cabinet, variant))

    def records(self, spec: GameSpec[Any], variant: str) -> Board:
        """Return the game's top 10 at ``variant``, from every synced game (none: unreadable)."""
        found = self._found(self.host.companion.scores)
        if not found:
            return Board(spec.ranking)
        return found[0].board(cabinet_of(spec), variant, spec.ranking)

    def finished(self, spec: GameSpec[Any], game: ArcadeGame, variant: str) -> str:
        """Note a finished game; return what to say about it (a new record, say)."""
        practice = practice_text(spec, variant, won=game.won)
        if practice is not None:
            return practice
        cabinet, finish = cabinet_of(spec), self.host.companion.finish_game
        found = self._found(
            lambda: finish(cabinet, game.score, variant, game.seconds, won=game.won)
        )
        return finished_text(found[0]) if found else ""

    def prize_earned(self, spec: GameSpec[Any]) -> str | None:
        """Note a prize box earned; return what to say (``None``: it couldn't be noted)."""
        cabinet = cabinet_of(spec)
        found = self._found(lambda: self.host.companion.earn_box(cabinet))
        if not found:
            return None
        self.show_boxes(cabinet)
        return box_text(cabinet, found[0])

    def say(self, message: str) -> None:
        """Show ``message`` at the bottom of the screen."""
        self.host.toast(message)

    def extras(self, spec: GameSpec[Any]) -> list[ft.Control]:
        """Return a Prizes button for a game with prizes (nothing for one without)."""
        cabinet = cabinet_of(spec)
        if not has_prizes(cabinet):
            return []
        self.prizes_button = ft.TextButton("Prizes", on_click=lambda _e: self.show_prizes(cabinet))
        self.show_boxes(cabinet)
        return [self.prizes_button]

    def show_prizes(self, cabinet: Cabinet) -> PrizesPopup:
        """Pop up ``cabinet``'s prizes; return the pop-up."""
        popup = PrizesPopup(self.host, cabinet, closed=lambda: self.show_boxes(cabinet))
        popup.show()
        return popup

    def show_boxes(self, cabinet: Cabinet) -> None:
        """Show how many of ``cabinet``'s prize boxes wait, on the Prizes button."""
        button = self.prizes_button
        found: list[Collection] = self._found(self.host.companion.prizes) if button else []
        if button is None or not found:
            return
        button.content = button_text(found[0], cabinet)
        with contextlib.suppress(RuntimeError):  # not on the page yet
            button.update()
