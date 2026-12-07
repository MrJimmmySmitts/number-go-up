"""A side quest's card: a game's icon, what it's about, its record, and the way in.

A game that hasn't been built yet says it's coming, with no way in.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from numbergoup.games.cabinets import Cabinet
from numbergoup.ui_qt.arcade.shelf import COMING, OWN_PAGES, built
from numbergoup.ui_qt.style import rgba, set_kind
from numbergoup.wording.arcade import record_note
from numbergoup.wording.taproom import GAME_ICONS

if TYPE_CHECKING:
    from numbergoup.games.arcade.scores import Scores
    from numbergoup.ui_qt.host import QuestsHost

ICON_SIZE = 56


class QuestCard(QFrame):
    """One game: what it's about, its best score, and Play."""

    def __init__(self, host: QuestsHost, cabinet: Cabinet, parent: QWidget | None = None) -> None:
        """Show ``cabinet``."""
        super().__init__(parent)
        self.host = host
        self.cabinet = cabinet
        self.setObjectName("roomCard")
        ready = built(cabinet)
        set_kind(self, built=ready)
        colour = host.colours.primary
        box = QVBoxLayout(self)
        box.setContentsMargins(16, 14, 16, 14)
        box.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(12)
        icon = QLabel(GAME_ICONS[cabinet])
        icon.setObjectName("roomIcon")
        icon.setFixedSize(ICON_SIZE, ICON_SIZE)
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setStyleSheet(f"background: {rgba(colour, 0.16)};")
        top.addWidget(icon)
        name = QLabel(cabinet.label)
        name.setObjectName("heading")
        name.setWordWrap(True)
        top.addWidget(name, 1)
        box.addLayout(top)

        blurb = QLabel(cabinet.blurb)
        blurb.setObjectName("small")
        blurb.setWordWrap(True)
        box.addWidget(blurb)
        box.addStretch(1)

        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        self.note = QLabel(COMING)
        self.note.setObjectName("faint")
        bottom.addWidget(self.note, 1)
        self.play = QPushButton("Play ›")
        set_kind(self.play, kind="primary", size="small")
        self.play.setEnabled(ready)
        self.play.setToolTip(f"Play {cabinet.label}" if ready else f"{cabinet.label}: {COMING}.")
        self.play.clicked.connect(lambda _checked=False: host.open_game(cabinet))
        bottom.addWidget(self.play, 0, Qt.AlignmentFlag.AlignBottom)
        box.addLayout(bottom)

    def show_best(self, scores: Scores) -> None:
        """Show the record so far (once the game's been built)."""
        if not self.play.isEnabled() or self.cabinet in OWN_PAGES:
            return
        self.note.setText(record_note(scores, self.cabinet))

    def show_note(self, words: str) -> None:
        """Show ``words`` where the record goes (for a game that keeps no scores)."""
        self.note.setText(words)
