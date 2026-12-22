"""A game's page: arcadeshell's, with the way back to the Town Square and Prizes.

It takes the place of the Town Square's panels until Back or Esc. The page
itself (the score bar, the game, pausing, variants and records) is
arcadeshell's :class:`~arcadeshell.qt.page.GamePage`; what lasts is kept in the
open profile by a :class:`~numbergoup.ui_qt.arcade.keeper.BookKeeper`. A game
with prizes gets a Prizes button, showing how many boxes wait, and while a Vault
of the Ancients is played, Magical Locks' own Charms and Abandon vault show
(:mod:`magicallocks.desktop.vaultbar`), or in The Hourglass its Unlocks
(:mod:`magicallocks.desktop.glassbar`). Its stones and figures have tooltips
(:mod:`numbergoup.ui_qt.arcade.locks_tips`). Its first game comes after the tour of its modes
(:mod:`numbergoup.ui_qt.arcade.locks_tour`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from arcadeshell.qt.page import GamePage
from magicallocks.desktop.glassbar import GlassButton
from magicallocks.desktop.vaultbar import VaultButtons
from PySide6.QtWidgets import QPushButton, QWidget

from numbergoup.games.cabinets import Cabinet
from numbergoup.games.prizes.catalogue import has_prizes
from numbergoup.motion import moves
from numbergoup.shelf import cabinet_of
from numbergoup.ui_qt import motion
from numbergoup.ui_qt.arcade.keeper import BookKeeper
from numbergoup.ui_qt.arcade.locks_tips import LocksTips
from numbergoup.ui_qt.arcade.locks_tour import LocksTour
from numbergoup.ui_qt.arcade.prizes import PrizesDialog
from numbergoup.ui_qt.style import set_kind
from numbergoup.wording.prizes import button_text

if TYPE_CHECKING:
    from arcadeshell.spec import GameSpec

    from numbergoup.ui_qt.host import ArcadeHost


class ArcadePage(GamePage):
    """One game, full size."""

    def __init__(self, host: ArcadeHost, parent: QWidget | None = None) -> None:
        """Build the page; :meth:`play` puts a game on it."""
        self.app = host
        keeper = BookKeeper(host, self._show_boxes)
        super().__init__(keeper, host.close_game, "‹ The Town Square", parent)
        self.prizes = QPushButton("Prizes")
        set_kind(self.prizes, kind="secondary")
        self.prizes.clicked.connect(lambda _checked=False: self.show_prizes())
        self.extras.addWidget(self.prizes)
        self.keeper = keeper
        self.vault = VaultButtons(self, keeper.vaults, keeper.relics, host.say)
        self.locks_tour = LocksTour(self, host)
        self.locks_tips = LocksTips(self)
        self.unlocks = GlassButton(self, keeper.glass, lambda: moves(motion.level()))

    def play(self, spec: GameSpec[Any], seed: int | None = None) -> None:
        """Put a new game of ``spec`` on the page (from ``seed``, or a random one)."""
        super().play(spec, seed)
        self.prizes.setVisible(has_prizes(cabinet_of(spec)))
        self.locks_tips.show(on=cabinet_of(spec) is Cabinet.MINES)
        self._show_boxes()
        self.locks_tour.offer()

    def closing(self) -> None:
        """Stop the game, and keep a vault still waiting and a run's shards: the page is going."""
        super().closing()
        self.keeper.vaults.flush()
        self.keeper.glass.settle()

    def show_prizes(self) -> PrizesDialog | None:
        """Open the game's Prizes window, and wait for it to close; return it."""
        spec = self.view.spec
        if spec is None:
            return None
        dialog = PrizesDialog(self.app, cabinet_of(spec))
        dialog.exec()
        self._show_boxes()
        return dialog

    def _show_boxes(self) -> None:
        """Show how many prize boxes wait, on the Prizes button."""
        spec = self.view.spec
        collection = self.app.call(self.app.book.prizes.collection)
        if spec is not None and collection is not None:
            self.prizes.setText(button_text(collection, cabinet_of(spec)))
