"""A game on the phone: arcadeshell's game screen, keeping what lasts in the open profile.

The screen itself (the figures, the play area, its touches and controls, Pause,
New game and help) is arcadeshell's :class:`~arcadeshell.flet.screen.GameScreen`.
A :class:`PhoneKeeper` is the app as that screen sees it: the variant last
picked for each game, the records (a top 10 at each variant, from every
device that's synced),
the finished games and the prize boxes they earn, all noted on the phone's copy
of the profile, which then syncs like everything else. A game with prizes gets
a Prizes button beside its name, showing how many boxes wait.

Magical Locks' player is an arcanist, who brings their Vaults of the Ancients
(:class:`~numbergoup.shelf.vaults.KeptVaults`, kept on this phone), and while
the vault is picked its own Charms and Abandon vault show beside the name
(:mod:`magicallocks.phone.vaultbar`), with its Compendium in every mode.
A vault waiting to be kept is written as the game stops (:func:`stop_game`), and a run of
The Hourglass pays its shards, which its jewellery box takes
(:mod:`magicallocks.phone.glassbar`). Its first game comes after the tour of its modes
(:func:`take_locks_tour`).
"""

from __future__ import annotations

import contextlib
from typing import TYPE_CHECKING, Any

import flet as ft
from arcadeshell.flet.screen import GameScreen
from arcadeshell.flet.title_button import title_button
from arcadeshell.flet.tour import PhoneTour
from arcadeshell.spec import join_variant
from fortuneteller.embed import Teller
from magicallocks.embed import Arcanist, Glass, GlassKeeper, picked
from magicallocks.phone.compendium import CompendiumButton
from magicallocks.phone.glassbar import GlassButton
from magicallocks.phone.vaultbar import VaultButtons
from recordkit.board import Board

from numbergoup.games.arcade.player import Player
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.prizes.catalogue import has_prizes
from numbergoup.motion import MEDIUM_MS, duration, moves
from numbergoup.shelf import cabinet_of, practice_text
from numbergoup.shelf.fortune import teller_of
from numbergoup.shelf.locks_controls import LocksControls, played_with
from numbergoup.shelf.mines import opens_next
from numbergoup.shelf.vaults import KeptVaults
from numbergoup.ui_mobile.views.prizes_view import PrizesPopup
from numbergoup.wording.arcade import finished_text
from numbergoup.wording.prizes import box_text, button_text

if TYPE_CHECKING:
    from collections.abc import Iterable

    from arcadekit.core import ArcadeGame
    from arcadeshell.spec import GameSpec
    from arcadeshell.tour import GameTour
    from greenhouse.phone.screen import GreenhouseScreen
    from sketchkit.palette import Palette

    from numbergoup.games.prizes.collection import Collection
    from numbergoup.ui_mobile.views.host import ScreenHost


def game_screen(host: ScreenHost, spec: GameSpec[Any], seed: int | None = None) -> GameScreen:
    """Return a screen with a new game of ``spec`` (from ``seed``, or a random one)."""
    keeper = PhoneKeeper(host)
    screen = GameScreen(keeper, played_with(spec, keeper.controls), seed)
    keeper.screen = screen
    return screen


def stop_game(screen: GameScreen | GreenhouseScreen) -> None:
    """Stop ``screen``'s game (it's left, or the app's in the background), keeping what waits."""
    screen.stop()
    host = getattr(screen, "host", None)  # (the Greenhouse's screen has no keeper)
    if isinstance(host, PhoneKeeper):
        host.vaults.flush()
        host.glass.settle()


def take_locks_tour(host: ScreenHost, screen: GameScreen, *, asked: bool) -> PhoneTour | None:
    """Tour Magical Locks' modes on ``screen``, just started, if it's due or ``asked`` for."""
    if cabinet_of(screen.spec) is not Cabinet.MINES:
        return None
    found: list[GameTour | None] = []
    host.attempt(lambda: found.append(host.companion.locks_tour(asked=asked)))
    if not found or found[0] is None:
        return None
    ms = duration(MEDIUM_MS, host.motion)
    tour = PhoneTour(screen, found[0], fade_ms=ms)
    tour.start()
    return tour


class PhoneKeeper:
    """The phone app, as a game screen sees it: arcadeshell's ``FletHost``."""

    def __init__(self, host: ScreenHost) -> None:
        """Keep the games' records in ``host``'s open profile."""
        self.host = host
        self.prizes_button: ft.OutlinedButton | None = None  # once a game with prizes asks
        self.screen: GameScreen | None = None  # (once it's built)
        self.vaults = KeptVaults(PhoneVaults(host), host.toast)
        self.glass = GlassKeeper(PhoneGlass(host))
        self.vault: VaultButtons | None = None  # once Magical Locks asks
        self.unlocks: GlassButton | None = None  # and for The Hourglass
        self.compendium: CompendiumButton | None = None  # and for its words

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

    def player(self, spec: GameSpec[Any]) -> Player | Arcanist | Teller:
        """Return the game's stat's level and what's worn in it now (plain, if unreadable).

        Magical Locks' is an arcanist: where their vaults are kept, and their controls.
        The Fortune Teller's is a teller: the card back they picked, kept on this phone.
        """
        cabinet = cabinet_of(spec)
        if cabinet is Cabinet.MINES:
            return Arcanist(self.vaults, self.glass, self.controls.used(touch=True))
        found = self._found(lambda: self.host.companion.player(cabinet))
        player = found[0] if found else Player()
        if cabinet is not Cabinet.FORTUNE:
            return player
        back = self._found(self.host.companion.card_back) or [""]
        return teller_of(player.level, back[0], self._keep_back)

    def _keep_back(self, key: str) -> None:
        """Keep the card back ``key`` as The Fortune Teller's on this phone."""
        self.host.attempt(lambda: self.host.companion.set_card_back(key))

    @property
    def controls(self) -> LocksControls:
        """The controls Magical Locks is played with on this phone (Standard, if unreadable)."""
        found = self._found(self.host.companion.locks_controls)
        return found[0] if found else LocksControls.STANDARD

    def variant(self, spec: GameSpec[Any]) -> str:
        """Return the variant last picked for the game (``""``: its first)."""
        modes = [mode for mode, _name in spec.modes] or [""]
        picks = [join_variant(key, mode) for key, _name in spec.variants for mode in modes]
        keys = [spec.first_variant(), *picks] if picks else []
        cabinet = cabinet_of(spec)
        found = self._found(lambda: self.host.companion.variant(cabinet, keys)) if keys else []
        return str(found[0]) if found else ""

    def remember_variant(self, spec: GameSpec[Any], variant: str) -> None:
        """Remember ``variant`` for the game, on this phone (as ``opens_next`` has it)."""
        cabinet = cabinet_of(spec)
        locks = cabinet is Cabinet.MINES
        kept = opens_next(variant, self.variant(spec)) if locks else variant
        self.host.attempt(lambda: self.host.companion.set_variant(cabinet, kept))
        if self.vault is not None:
            self.vault.show(shown=picked(variant))
        if self.unlocks is not None:
            self.unlocks.show(variant)

    def records(self, spec: GameSpec[Any], variant: str) -> Board:
        """Return the game's top 10 at ``variant``, from every synced game (none: unreadable)."""
        found = self._found(self.host.companion.scores)
        if not found:
            return Board(spec.ranking)
        return found[0].board(cabinet_of(spec), variant, spec.ranking)

    def finished(self, spec: GameSpec[Any], game: ArcadeGame, variant: str) -> str:
        """Note a finished game; return what to say about it (a new record, say)."""
        practice = practice_text(spec, variant, game)
        if practice is not None:
            if game.won:
                self.remember_variant(spec, variant)  # (a lesson learnt: on to The Vault)
            self.glass.settle()  # (a run pays its shards)
            if self.unlocks is not None:
                self.unlocks.refresh()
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
        """Return a Prizes button for a game with prizes; Magical Locks' own buttons."""
        cabinet = cabinet_of(spec)
        if cabinet is Cabinet.MINES:
            return self._locks_buttons(spec)
        if not has_prizes(cabinet):
            return []
        self.prizes_button = title_button("Prizes", lambda: self.show_prizes(cabinet))
        self.show_boxes(cabinet)
        return [self.prizes_button]

    def _locks_buttons(self, spec: GameSpec[Any]) -> list[ft.Control]:
        """Return the vault's buttons, The Hourglass's Unlocks, and Compendium for any mode."""
        self.vault = VaultButtons(
            self.page, self._game, self.vaults, self.relics, self.say, self._again
        )
        self.vault.show(shown=picked(self.variant(spec)))
        self.unlocks = GlassButton(
            self.page, lambda: self.screen, self.glass, lambda: moves(self.host.motion)
        )
        self.unlocks.show(self.variant(spec))
        self.compendium = CompendiumButton(self.page, lambda: self.screen)
        return [*self.vault.controls, self.unlocks.button, self.compendium.button]

    def relics(self) -> list[str]:
        """Return the relics found in Magical Locks' vaults, on every device (none: unreadable)."""
        found = self._found(self.host.companion.relics)
        return found[0] if found else []

    def _game(self) -> ArcadeGame | None:
        return self.screen.play.game if self.screen is not None else None

    def _again(self) -> None:
        if self.screen is not None:
            self.screen.new_game()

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


class PhoneGlass:
    """The phone's shards and crystals, as Magical Locks' ``GlassKeeper`` reaches them.

    A problem is shown (by ``host``) and comes to nothing: nothing earned or bought.
    """

    def __init__(self, host: ScreenHost) -> None:
        """Reach them through ``host``'s companion."""
        self.host = host

    def glass(self) -> Glass:
        """Return the shards and crystals (none: unreadable)."""
        found: list[Glass] = []
        self.host.attempt(lambda: found.append(self.host.companion.glass()))
        return found[0] if found else Glass()

    def earn(self, shards: int) -> bool:
        """Note ``shards`` earned; return whether they were."""
        return self.host.attempt(lambda: self.host.companion.earn_shards(shards))

    def fill(self, key: str, shards: int) -> bool:
        """Pour ``shards`` into the unlock ``key``'s crystals; return whether any went in."""
        found: list[bool] = []
        self.host.attempt(lambda: found.append(self.host.companion.fill_crystal(key, shards)))
        return bool(found and found[0])


class PhoneVaults:
    """The phone's vaults, as :class:`~numbergoup.shelf.vaults.KeptVaults` reaches them.

    A problem is shown (by ``host``) and comes to nothing: no vault read, nothing kept.
    """

    def __init__(self, host: ScreenHost) -> None:
        """Reach the vaults through ``host``'s companion."""
        self.host = host

    def form(self, mode: str) -> str | None:
        """Return the JSON of ``mode``'s vault in play (``None``: none, or unreadable)."""
        found: list[str | None] = []
        self.host.attempt(lambda: found.append(self.host.companion.form(mode)))
        return found[0] if found else None

    def keep(self, mode: str, form: str) -> None:
        """Keep ``form`` as ``mode``'s vault in play."""
        self.host.attempt(lambda: self.host.companion.keep(mode, form))

    def drop(self, mode: str) -> None:
        """Let ``mode``'s vault go."""
        self.host.attempt(lambda: self.host.companion.drop(mode))

    def note_relics(self, keys: Iterable[str]) -> list[str]:
        """Note the relics in ``keys`` not noted before; return them."""
        found: list[list[str]] = []
        self.host.attempt(lambda: found.append(self.host.companion.note_relics(list(keys))))
        return found[0] if found else []
