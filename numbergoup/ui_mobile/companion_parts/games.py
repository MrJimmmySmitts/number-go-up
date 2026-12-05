"""The Tavern on the phone: the Taproom's takings, the games' records, and the Garden Shed.

:class:`Games` is the part of the companion the Tavern, game and Shed screens
use. A finished game and the Shed's work are changes, so they sync like
everything else; the variant last picked for a game stays on this phone.
"""

from __future__ import annotations

from numbergoup.games.arcade.scores import Scores
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.shed.shed import Act, Shed
from numbergoup.service.arcade import Finished, variant_setting
from numbergoup.ui_mobile.companion_parts.open_profile import OpenProfile
from numbergoup.ui_mobile.tavern import Tavern, tavern_of


class Games(OpenProfile):
    """The companion's Tavern and games (a part of it)."""

    def tavern(self) -> Tavern:
        """Return what the Tavern screen shows."""
        return self._with_book(tavern_of)

    def collect(self) -> int:
        """Collect the Taproom's takings; return the coin."""
        return self._change(lambda book: book.taproom.collect())

    def scores(self) -> Scores:
        """Return the games' records (from every device that's synced)."""
        return self._with_book(lambda book: book.arcade.scores())

    def stat_level(self, cabinet: Cabinet) -> int:
        """Return the level of ``cabinet``'s stat (Hearth's, for Snake)."""
        return self._with_book(lambda book: book.arcade.stat_level(cabinet))

    def variant(self, cabinet: Cabinet, keys: list[str]) -> str:
        """Return the variant last picked for ``cabinet``: one of ``keys``, at first the first."""
        if not keys:
            return ""
        stored = self._with_book(lambda book: book.setting(variant_setting(cabinet), keys[0]))
        return stored if stored in keys else keys[0]

    def set_variant(self, cabinet: Cabinet, variant: str) -> None:
        """Remember ``variant`` as the one picked for ``cabinet`` (on this phone)."""
        self._with_book(lambda book: book.set_setting(variant_setting(cabinet), variant))

    def finish_game(
        self, cabinet: Cabinet, score: int, variant: str, seconds: float, *, won: bool
    ) -> Finished:
        """Note a finished game; return it with the records before it."""
        return self._change(
            lambda book: book.arcade.finish(cabinet, score, variant, seconds, won=won)
        )

    def shed(self) -> Shed:
        """Return the Garden Shed as it is now."""
        return self._with_book(lambda book: book.shed.state())

    def tend(self, act: Act) -> None:
        """Do ``act`` in the Garden Shed now.

        Raises:
            UserError: if it can't be done now (saying why).
        """
        self._change(lambda book: book.shed.act(act))
