"""The Side Quests panel: the games as cards, a page at a time, like the task boards."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from numbergoup.games.cabinets import Cabinet
from numbergoup.ui_qt.gallery.carousel import Carousel
from numbergoup.ui_qt.quests.card import QuestCard
from numbergoup.wording.shed import shed_note

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import QuestsHost

TITLE = "Side Quests"
SUBTITLE = "games, for fun between tasks"


class SideQuestsPanel(QFrame):
    """Every game as a card in a carousel, each with its record and Play."""

    def __init__(self, host: QuestsHost, parent: QWidget | None = None) -> None:
        """Build the panel; call :meth:`refresh` when a game is finished."""
        super().__init__(parent)
        self.host = host
        self.setObjectName("card")
        box = QVBoxLayout(self)
        box.setContentsMargins(18, 12, 18, 12)
        box.setSpacing(8)
        top = QHBoxLayout()
        top.setSpacing(8)
        heading = QLabel(TITLE)
        heading.setObjectName("heading")
        top.addWidget(heading)
        self._subtitle = QLabel(SUBTITLE)
        self._subtitle.setObjectName("faint")
        top.addWidget(self._subtitle)
        top.addStretch(1)
        box.addLayout(top)
        self.gallery = Carousel()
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
        """Show each game's latest record (the Garden Shed's: how its plants are)."""
        book = self.host.book
        scores = self.host.call(book.arcade.scores)
        if scores is not None:
            for card in self.cards:
                card.show_best(scores)
        shed = self.host.call(book.shed.state)
        if shed is not None:
            card = next(card for card in self.cards if card.cabinet is Cabinet.SHED)
            card.show_note(shed_note(shed))
