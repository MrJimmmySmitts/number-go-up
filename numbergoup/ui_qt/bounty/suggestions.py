"""Suggestions once the dailies are done (Qt): a few more everyday things, to tick off too.

The Bounty Board's list and the mini window's Tasks page show them under "all done":
default tasks you don't have yet (:class:`~numbergoup.service.suggestions.SuggestionService`),
each with what it pays and an open ring to click if it was done, and **Other ideas**
to deal others. Ticking one off adds it to your tasks and logs it, with its reward.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from numbergoup.design import LABEL_SMALL, SPACE_M, SPACE_S, SPACE_XS
from numbergoup.palette import rarity_colour
from numbergoup.pocket.words import (
    ALSO_DONE,
    ALSO_DONE_TIP,
    DID_IT,
    OTHER_IDEAS,
    OTHER_IDEAS_TIP,
    idea_line,
)
from numbergoup.ui_qt.pictures import show_coins
from numbergoup.ui_qt.rewards import reward
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.widgets.ring_button import RingButton
from numbergoup.ui_qt.widgets.tip import card

if TYPE_CHECKING:
    from numbergoup.catalogue import CatalogueItem
    from numbergoup.ui_qt.host import SuggestionHost


class SuggestionRow(QFrame):
    """One suggestion: its title, what it pays, and an open ring to click if it was done."""

    def __init__(self, host: SuggestionHost, item: CatalogueItem) -> None:
        """Show ``item``; clicking its ring does it."""
        super().__init__()
        self.host = host
        self.item = item
        palette = host.colours
        self.setObjectName("questRow")
        row = QHBoxLayout(self)
        row.setContentsMargins(SPACE_M, SPACE_S, SPACE_S, SPACE_S)
        row.setSpacing(SPACE_S)
        colour = rarity_colour(item.rarity, palette)
        self.done = RingButton(palette, colour)
        self.done.setToolTip(card(palette, DID_IT, details=(item.title,)))
        self.done.clicked.connect(lambda _checked=False: self.did_it())
        row.addWidget(self.done, 0, Qt.AlignmentFlag.AlignTop)
        words = QVBoxLayout()
        words.setSpacing(SPACE_XS)
        title = QLabel(item.title)
        title.setWordWrap(True)
        words.addWidget(title)
        line = QLabel()
        line.setStyleSheet(f"color: {colour}; font-size: {LABEL_SMALL.size}px;")
        show_coins(line, idea_line(item))
        words.addWidget(line)
        row.addLayout(words, 1)
        self.setToolTip(
            card(
                palette,
                item.title,
                kind=f"{item.rarity.label} suggestion",
                details=(ALSO_DONE_TIP,),
                hint="Click the ring if you did it today.",
            )
        )

    def did_it(self) -> None:
        """Add it to your tasks and log it done today, with its reward."""
        host = self.host
        page = self.window()
        origin = self.done.mapTo(page, QPoint(self.done.width() + 6, -2))
        outcome = host.call(host.book.suggestions.do, self.item.title)
        if outcome is not None:
            reward(page, origin, outcome, host.colours, host.sounds)


def suggestion_rows(host: SuggestionHost) -> list[QWidget]:
    """Return the suggestions' heading, rows and Other ideas button (none if nothing's left)."""
    items = host.book.suggestions.today()
    if not items:
        return []
    heading = QLabel(ALSO_DONE)
    heading.setObjectName("small")
    heading.setToolTip(ALSO_DONE_TIP)
    rows: list[QWidget] = [heading, *(SuggestionRow(host, item) for item in items)]
    other = QPushButton(f"🎲  {OTHER_IDEAS}")
    set_kind(other, kind="secondary", size="small")
    other.setToolTip(card(host.colours, OTHER_IDEAS, details=(OTHER_IDEAS_TIP,)))
    other.clicked.connect(lambda _checked=False: host.call(host.book.suggestions.reroll))
    rows.append(other)
    return rows
