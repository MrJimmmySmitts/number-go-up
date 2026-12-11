"""A game's Prizes window (Qt): open boxes, and wear or buy its cosmetics.

The boxes waiting and the shards are at the top, with Open and what the last box
held; the odds are shown as they are. Below, each slot lists its cosmetics
(placeholders: a colour swatch and a name) with a button: Wear, Take off, or Buy
with shards. What's worn shows from the next game.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from numbergoup.games.cabinets import Cabinet
from numbergoup.games.prizes.collection import Collection
from numbergoup.ui_qt.style import set_kind
from numbergoup.wording.prizes import (
    BUY,
    TAKE_OFF,
    WEAR,
    Choice,
    choices,
    odds_text,
    opened_text,
    summary_text,
)

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import ArcadeHost

SWATCH = 18  # pixels


class PrizesDialog(QDialog):
    """One game's prizes."""

    def __init__(self, host: ArcadeHost, cabinet: Cabinet) -> None:
        """Build the window for ``cabinet``'s prizes, as they are now."""
        super().__init__(host.dialog_parent())
        self.host = host
        self.cabinet = cabinet
        self.setWindowTitle(f"{cabinet.label} prizes")
        self.setMinimumSize(520, 600)
        box = QVBoxLayout(self)
        self.summary = QLabel("")
        self.summary.setObjectName("pageTitle")
        box.addWidget(self.summary)
        top = QHBoxLayout()
        self.open_button = QPushButton("Open a box")
        set_kind(self.open_button, kind="primary")
        self.open_button.clicked.connect(lambda _checked=False: self.open_box())
        top.addWidget(self.open_button)
        self.held = QLabel("")
        top.addWidget(self.held, 1)
        box.addLayout(top)
        odds = QLabel(odds_text())
        odds.setObjectName("faint")
        box.addWidget(odds)
        self.list = QWidget()
        self.rows = QVBoxLayout(self.list)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.list)
        box.addWidget(scroll, 1)
        note = QLabel("What you wear shows from your next game.")
        note.setObjectName("faint")
        box.addWidget(note)
        self.buttons: dict[str, QPushButton] = {}  # by cosmetic key
        self.refresh()

    def refresh(self) -> None:
        """Show the boxes, shards and cosmetics as they are now."""
        collection = self.host.call(self.host.book.prizes.collection)
        if collection is None:
            return
        self.summary.setText(summary_text(collection, self.cabinet))
        self.open_button.setEnabled(collection.boxes_for(self.cabinet) > 0)
        self._fill(collection)

    def open_box(self) -> None:
        """Open a box, and say what it held."""
        opened = self.host.call(self.host.book.prizes.open_box, self.cabinet)
        if opened is not None:
            self.host.sounds.play("prize_box")
            self.held.setText(opened_text(opened))
        self.refresh()

    def choose(self, choice: Choice) -> None:
        """Do what ``choice``'s button says: wear, take off or buy its cosmetic."""
        prizes, cosmetic = self.host.book.prizes, choice.cosmetic
        if choice.action == WEAR:
            self.host.call(prizes.wear, cosmetic)
        elif choice.action == TAKE_OFF:
            self.host.call(prizes.take_off, cosmetic.cabinet, cosmetic.slot)
        elif choice.action == BUY:
            self.host.call(prizes.buy, cosmetic)
        self.refresh()

    def _fill(self, collection: Collection) -> None:
        while self.rows.count():
            item = self.rows.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.deleteLater()
        self.buttons = {}
        for slot, row_choices in choices(collection, self.cabinet):
            heading = QLabel(slot.label)
            heading.setStyleSheet("font-weight: 600;")
            self.rows.addWidget(heading)
            for choice in row_choices:
                self.rows.addWidget(self._row(choice))
        self.rows.addStretch(1)

    def _row(self, choice: Choice) -> QWidget:
        row = QWidget()
        line = QHBoxLayout(row)
        line.setContentsMargins(0, 0, 0, 0)
        swatch = QLabel()
        swatch.setFixedSize(SWATCH, SWATCH)
        swatch.setStyleSheet(f"background: {choice.cosmetic.colour}; border-radius: 4px;")
        line.addWidget(swatch)
        line.addWidget(QLabel(choice.text), 1)
        button = QPushButton(choice.button)
        set_kind(button, kind="secondary")
        button.setEnabled(choice.enabled)
        button.clicked.connect(lambda _checked=False, c=choice: self.choose(c))
        line.addWidget(button)
        self.buttons[choice.cosmetic.key] = button
        return row
