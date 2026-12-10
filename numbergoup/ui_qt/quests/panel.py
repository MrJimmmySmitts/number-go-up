"""The Side Quests panel: the games as an even grid of cards, paged like the task boards."""

from __future__ import annotations

from typing import TYPE_CHECKING

from greenhouse.words import note
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget

from numbergoup.design import SPACE_L, SPACE_M, SPACE_XL
from numbergoup.games.cabinets import Cabinet
from numbergoup.ui_qt.gallery.card_grid import CardGrid
from numbergoup.ui_qt.quests.card import CARD_HEIGHT, LEAST_WIDTH, MOST_WIDTH, QuestCard
from numbergoup.ui_qt.widgets.banner import with_banner

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import QuestsHost

TITLE = "Side Quests"
SUBTITLE = "games, for fun between tasks"


class SideQuestsPanel(QFrame):
    """Every game as a card in a grid, each with its record; a card opens its game."""

    def __init__(self, host: QuestsHost, parent: QWidget | None = None) -> None:
        """Build the panel; call :meth:`refresh` when a game is finished."""
        super().__init__(parent)
        self.host = host
        self.setObjectName("card")
        box = QVBoxLayout()
        box.setContentsMargins(SPACE_XL, SPACE_L, SPACE_XL, SPACE_L)
        box.setSpacing(SPACE_M)
        top = with_banner(self, box)
        top.setSpacing(8)
        heading = QLabel(TITLE)
        heading.setObjectName("heading")
        top.addWidget(heading)
        self._subtitle = QLabel(SUBTITLE)
        self._subtitle.setObjectName("small")
        top.addWidget(self._subtitle)
        top.addStretch(1)
        self.gallery = CardGrid(
            least_width=LEAST_WIDTH, most_width=MOST_WIDTH, card_height=CARD_HEIGHT
        )
        self.cards = [QuestCard(host, cabinet) for cabinet in Cabinet]
        for card in self.cards:
            self.gallery.add(card)
        box.addWidget(self.gallery, 1)
        self.refresh()

    def fit_to(self, *, short: bool, narrow: bool) -> None:
        """Show the compact form when the panel is one row tall or one column wide."""
        del short  # the cards are one row anyway
        self._subtitle.setVisible(not narrow)

    def refresh(self) -> None:
        """Show each game's latest record (the Greenhouse's: how its plants are)."""
        book = self.host.book
        scores = self.host.call(book.arcade.scores)
        if scores is not None:
            for card in self.cards:
                card.show_best(scores)
        shed = self.host.call(book.shed.state)
        if shed is not None:
            card = next(card for card in self.cards if card.cabinet is Cabinet.SHED)
            card.show_note(note(shed))
