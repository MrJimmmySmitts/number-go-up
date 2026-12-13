"""A side quest's card: a game's icon, what it's about and its record; the card is the way in.

The whole card is the button: a click (or Enter or Space once it has focus)
opens the game. It shows it can be pressed with a pointing hand and a highlight
on hover and focus. A game that hasn't been built yet says it's coming, and
can't be pressed. Its icon sits on a tile on the left, its name, what it's about
and its record beside it; the blurb gives way (clipped) rather than the card
growing.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeyEvent, QMouseEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from numbergoup.design import CORNER_M, SPACE_M, SPACE_S, SPACE_XS
from numbergoup.games.cabinets import Cabinet
from numbergoup.shelf import COMING, OWN_PAGES, built
from numbergoup.ui_qt.pictures import scaled_picture
from numbergoup.ui_qt.style import rgba, set_kind
from numbergoup.ui_qt.widgets.glow import Glow
from numbergoup.wording.arcade import GAME_ICONS, GAME_PICTURES, record_note

if TYPE_CHECKING:
    from numbergoup.games.arcade.scores import Scores
    from numbergoup.ui_qt.host import QuestsHost

ICON_SIZE = 48
LEAST_WIDTH = 248
"""The narrowest a card gets before its row takes one card fewer."""
MOST_WIDTH = 400
"""The widest a card gets."""
CARD_HEIGHT = 104
"""Every card's height: the name, two lines of what it's about, and its record."""
PRESS_KEYS = frozenset({Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space})


class QuestCard(QFrame):
    """One game, pressed as a whole to play: what it's about and its best score."""

    def __init__(self, host: QuestsHost, cabinet: Cabinet, parent: QWidget | None = None) -> None:
        """Show ``cabinet``."""
        super().__init__(parent)
        self.host = host
        self.cabinet = cabinet
        self.ready = built(cabinet)
        self._pressed = False
        self.setObjectName("roomCard")
        set_kind(self, built=self.ready)
        if self.ready:
            self.setAttribute(Qt.WidgetAttribute.WA_Hover)
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        colour = host.colours.primary
        row = QHBoxLayout(self)
        row.setContentsMargins(SPACE_M, SPACE_M, SPACE_M, SPACE_M)
        row.setSpacing(SPACE_M)
        icon = QLabel(GAME_ICONS[cabinet])
        icon.setObjectName("roomIcon")
        icon.setFixedSize(ICON_SIZE, ICON_SIZE)
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if cabinet in GAME_PICTURES:  # its own picture, in the icon's place
            icon.setPixmap(scaled_picture(GAME_PICTURES[cabinet], ICON_SIZE - 2 * SPACE_S))
        icon.setStyleSheet(f"background: {rgba(colour, 0.16)}; border-radius: {CORNER_M}px;")
        row.addWidget(icon, 0, Qt.AlignmentFlag.AlignTop)

        text = QVBoxLayout()
        text.setContentsMargins(0, 0, 0, 0)
        text.setSpacing(SPACE_XS)
        name = QLabel(cabinet.label)
        name.setObjectName("cardTitle")
        text.addWidget(name)
        blurb = QLabel(cabinet.blurb)
        blurb.setObjectName("small")
        blurb.setWordWrap(True)
        blurb.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        blurb.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Ignored)
        text.addWidget(blurb, 1)
        self.note = QLabel(COMING)
        self.note.setObjectName("small")
        text.addWidget(self.note)
        row.addLayout(text, 1)
        for label in self.findChildren(QLabel):  # presses reach the card
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.glow: Glow | None = Glow(self, colour, corner=CORNER_M) if self.ready else None

    def open_game(self) -> None:
        """Open the game, if it's built."""
        if self.ready:
            self.host.open_game(self.cabinet)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Start a press (the game opens when it's let go over the card)."""
        self._pressed = self.ready and event.button() == Qt.MouseButton.LeftButton
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Open the game when a press ends over the card, as a button would."""
        pressed, self._pressed = self._pressed, False
        if pressed and self.rect().contains(event.position().toPoint()):
            self.open_game()
        event.accept()

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 - Qt's name
        """Open the game with Enter or Space, as a button would."""
        if self.ready and Qt.Key(event.key()) in PRESS_KEYS:
            self.open_game()
            event.accept()
        else:
            super().keyPressEvent(event)

    def show_best(self, scores: Scores) -> None:
        """Show the record so far (once the game's been built)."""
        if not self.ready or self.cabinet in OWN_PAGES:
            return
        self.note.setText(record_note(scores, self.cabinet))

    def show_note(self, words: str) -> None:
        """Show ``words`` where the record goes (for a game that keeps no scores)."""
        self.note.setText(words)
