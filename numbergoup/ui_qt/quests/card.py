"""A side quest's card: a game's icon, what it's about and its record; the card is the way in.

The whole card is the button: a click (or Enter or Space once it has focus)
opens the game. It shows it can be pressed with a pointing hand, a chevron by
its name and a highlight on hover and focus. A game that hasn't been built yet
says it's coming, and can't be pressed.

The card fits the height the Side Quests panel gives it: the blurb gives way
(clipped) rather than the card growing past the panel's edge.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeyEvent, QMouseEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from numbergoup.games.cabinets import Cabinet
from numbergoup.ui_qt.arcade.shelf import COMING, OWN_PAGES, built
from numbergoup.ui_qt.style import rgba, set_kind
from numbergoup.wording.arcade import record_note
from numbergoup.wording.taproom import GAME_ICONS

if TYPE_CHECKING:
    from numbergoup.games.arcade.scores import Scores
    from numbergoup.ui_qt.host import QuestsHost

ICON_SIZE = 44
CHEVRON = "›"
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
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
        if self.ready:
            self.setAttribute(Qt.WidgetAttribute.WA_Hover)
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setToolTip(f"Play {cabinet.label}" if self.ready else f"{cabinet.label}: {COMING}.")
        colour = host.colours.primary
        box = QVBoxLayout(self)
        box.setContentsMargins(12, 10, 12, 10)
        box.setSpacing(6)

        top = QHBoxLayout()
        top.setSpacing(10)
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
        self.chevron = QLabel(CHEVRON)
        self.chevron.setObjectName("roomChevron")
        self.chevron.setVisible(self.ready)
        top.addWidget(self.chevron)
        box.addLayout(top)

        blurb = QLabel(cabinet.blurb)
        blurb.setObjectName("small")
        blurb.setWordWrap(True)
        blurb.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        blurb.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Ignored)
        box.addWidget(blurb, 1)

        self.note = QLabel(COMING)
        self.note.setObjectName("faint")
        box.addWidget(self.note)
        for label in self.findChildren(QLabel):  # presses reach the card
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def hasHeightForWidth(self) -> bool:  # noqa: N802 - Qt's name
        """Say no, so the scrolling row fits the card to its height, not its text's.

        Its wrapped labels would otherwise ask for their full height, and the
        row (a :class:`~PySide6.QtWidgets.QScrollArea`) would grow past the panel.
        """
        return False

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
