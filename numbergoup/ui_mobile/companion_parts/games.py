"""The games on the phone: coin, Side Quests, the games' records and prizes, the Greenhouse.

:class:`Games` is the part of the companion the Side Quests, game and Greenhouse
screens (and the coin in the top bar) use. A finished game and the Greenhouse's work are
changes, so they sync like everything else; the variant last picked for a game, Magical
Locks' controls and The Fortune Teller's card back stay on this phone.
"""

from __future__ import annotations

from arcadeshell.tour import GameTour
from greenhouse.embed import Act, Greenhouse

from numbergoup.games.arcade.player import Player
from numbergoup.games.arcade.scores import Scores
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.prizes.catalogue import Cosmetic, Slot
from numbergoup.games.prizes.collection import Collection
from numbergoup.service.arcade import Finished, variant_setting
from numbergoup.service.locks_tour import locks_tour
from numbergoup.service.prizes import Opened
from numbergoup.shelf.fortune import BACK_SETTING
from numbergoup.shelf.locks_controls import CONTROLS_SETTING, LocksControls, controls_named
from numbergoup.ui_mobile.companion_parts.open_profile import OpenProfile
from numbergoup.ui_mobile.quests import SideQuests, quests_of


class Games(OpenProfile):
    """The companion's coin, Side Quests and games (a part of it)."""

    def side_quests(self) -> SideQuests:
        """Return what the Side Quests screen shows."""
        return self._with_book(quests_of)

    def coin(self) -> int:
        """Return the coin there is to spend (from every device that's synced)."""
        return self._with_book(lambda book: book.coin.balance())

    def scores(self) -> Scores:
        """Return the games' records (from every device that's synced)."""
        return self._with_book(lambda book: book.arcade.scores())

    def player(self, cabinet: Cabinet) -> Player:
        """Return what the player brings to ``cabinet``'s game: the level and what's worn."""
        return self._with_book(
            lambda book: Player(
                book.arcade.level(),
                book.prizes.collection().worn_in(cabinet),
            )
        )

    def variant(self, cabinet: Cabinet, keys: list[str]) -> str:
        """Return the variant last picked for ``cabinet``: one of ``keys``, at first the first."""
        if not keys:
            return ""
        stored = self._with_book(lambda book: book.setting(variant_setting(cabinet), keys[0]))
        return stored if stored in keys else keys[0]

    def set_variant(self, cabinet: Cabinet, variant: str) -> None:
        """Remember ``variant`` as the one picked for ``cabinet`` (on this phone)."""
        self._with_book(lambda book: book.set_setting(variant_setting(cabinet), variant))

    def locks_controls(self) -> LocksControls:
        """Return the controls Magical Locks is played with on this phone."""
        return self._with_book(lambda book: controls_named(book.setting(CONTROLS_SETTING, "")))

    def set_locks_controls(self, choice: LocksControls) -> None:
        """Keep ``choice`` as the controls Magical Locks is played with on this phone."""
        self._with_book(lambda book: book.set_setting(CONTROLS_SETTING, choice.value))

    def card_back(self) -> str:
        """Return the card back picked for The Fortune Teller on this phone (``""``: none yet)."""
        return self._with_book(lambda book: str(book.setting(BACK_SETTING, "")))

    def set_card_back(self, key: str) -> None:
        """Keep the card back ``key`` as The Fortune Teller's on this phone."""
        self._with_book(lambda book: book.set_setting(BACK_SETTING, key))

    def locks_tour(self, *, asked: bool) -> GameTour | None:
        """Return Magical Locks' tour of its modes, if it's due here (or ``asked`` for)."""
        return self._with_book(lambda book: locks_tour(book, asked=asked))

    def finish_game(
        self, cabinet: Cabinet, score: int, variant: str, seconds: float, *, won: bool
    ) -> Finished:
        """Note a finished game; return it with the records before it."""
        return self._change(
            lambda book: book.arcade.finish(cabinet, score, variant, seconds, won=won)
        )

    def prizes(self) -> Collection:
        """Return the prize boxes, cosmetics, shards and what's worn (from every device)."""
        return self._with_book(lambda book: book.prizes.collection())

    def earn_box(self, cabinet: Cabinet) -> int:
        """Note a prize box earned in ``cabinet``; return how many of its boxes wait."""
        return self._change(lambda book: book.prizes.earn_box(cabinet))

    def open_box(self, cabinet: Cabinet) -> Opened:
        """Open one of ``cabinet``'s prize boxes; return what it held.

        Raises:
            UserError: if there's none to open.
        """
        return self._change(lambda book: book.prizes.open_box(cabinet))

    def buy(self, cosmetic: Cosmetic) -> None:
        """Buy ``cosmetic`` with shards.

        Raises:
            UserError: if it's owned, or there aren't enough shards.
        """
        self._change(lambda book: book.prizes.buy(cosmetic))

    def wear(self, cosmetic: Cosmetic) -> None:
        """Put ``cosmetic`` on.

        Raises:
            UserError: if it isn't owned.
        """
        self._change(lambda book: book.prizes.wear(cosmetic))

    def take_off(self, cabinet: Cabinet, slot: Slot) -> None:
        """Take off what's worn in ``cabinet``'s ``slot``."""
        self._change(lambda book: book.prizes.take_off(cabinet, slot))

    def shed(self) -> Greenhouse:
        """Return the Greenhouse as it is now."""
        return self._with_book(lambda book: book.shed.state())

    def gardener(self) -> int:
        """Return the gardener's level in the Greenhouse: the character's."""
        return self._with_book(lambda book: book.shed.level())

    def tend(self, act: Act) -> None:
        """Do ``act`` in the Greenhouse now.

        Raises:
            UserError: if it can't be done now (saying why).
        """
        self._change(lambda book: book.shed.act(act))
