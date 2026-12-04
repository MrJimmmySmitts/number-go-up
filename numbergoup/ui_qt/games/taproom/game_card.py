"""A game in the Taproom: its icon, stat and best score, and the way in.

A game that hasn't been built yet says it's coming, with no way in.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from numbergoup.games.cabinets import Cabinet
from numbergoup.palette import skill_colour
from numbergoup.ui_qt.arcade.shelf import COMING, OWN_PAGES, built
from numbergoup.ui_qt.style import rgba, set_kind
from numbergoup.wording.taproom import GAME_ICONS

if TYPE_CHECKING:
    from numbergoup.games.arcade.scores import Scores
    from numbergoup.ui_qt.host import TaproomHost

ICON_SIZE = 56


class GameCard(QFrame):
    """One game: what it's about, its best score, and Play."""

    def __init__(self, host: TaproomHost, cabinet: Cabinet, parent: QWidget | None = None) -> None:
        """Show ``cabinet``."""
        super().__init__(parent)
        self.host = host
        self.cabinet = cabinet
        self.setObjectName("roomCard")
        ready = built(cabinet)
        set_kind(self, built=ready)
        colour = skill_colour(cabinet.stat, host.colours)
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
        names = QVBoxLayout()
        names.setSpacing(2)
        name = QLabel(cabinet.label)
        name.setObjectName("heading")
        names.addWidget(name)
        stat = QLabel(f"{cabinet.stat.label} game")
        stat.setStyleSheet(f"color: {colour}; font-weight: 600;")
        names.addWidget(stat)
        top.addLayout(names, 1)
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
        cabinet = self.cabinet
        plays = scores.plays(cabinet)
        if not plays:
            self.note.setText("Not played yet")
        elif cabinet.timed:
            self.note.setText(f"{scores.wins(cabinet):,} won  ·  {plays:,} played")
        else:
            self.note.setText(f"Best {scores.best(cabinet):,}  ·  {plays:,} played")

    def show_note(self, words: str) -> None:
        """Show ``words`` where the record goes (for a game that keeps no scores)."""
        self.note.setText(words)
