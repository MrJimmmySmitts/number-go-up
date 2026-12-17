"""The spotlight tour's card: the stop's title and words, where the tour is, and its buttons.

Back, Next (Done at the last stop) and Skip tour. The buttons take no focus: the
spotlight keeps it, so the arrow keys, Enter and Esc work whatever was clicked last.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from numbergoup.design import SPACE_L, SPACE_S, SPACE_XL, SPACE_XS
from numbergoup.palette import Palette
from numbergoup.ui_qt.style import set_kind, stylesheet
from numbergoup.wording.tour import Stop, step_text

CARD_WIDTH = 320
"""The card's width, in pixels: room for two or three lines of words."""
KEYS_HINT = "← → to move  ·  Esc to leave"


def _label(text: str, name: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName(name)
    return label


def _button(text: str, kind: str) -> QPushButton:
    button = QPushButton(text)
    set_kind(button, kind=kind)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    button.setAutoDefault(False)
    return button


class TourCard(QFrame):
    """The card beside the spotlight, about the stop it lights."""

    def __init__(self, palette: Palette, parent: QWidget | None = None) -> None:
        """Build the card in ``palette``; :meth:`show_stop` fills it.

        It carries the app's stylesheet itself: the spotlight it sits on lies over the
        whole window, outside the styled page.
        """
        super().__init__(parent)
        self.setObjectName("card")
        self.setStyleSheet(stylesheet(palette))
        self.setFixedWidth(CARD_WIDTH)
        box = QVBoxLayout(self)
        box.setContentsMargins(SPACE_XL, SPACE_L, SPACE_XL, SPACE_L)
        box.setSpacing(SPACE_XS)
        top = QHBoxLayout()
        top.setSpacing(SPACE_S)
        self.title = _label("", "heading")
        top.addWidget(self.title, 1)
        self.step = _label("", "small")
        top.addWidget(self.step, alignment=Qt.AlignmentFlag.AlignTop)
        box.addLayout(top)
        self.text = _label("", "subtitle")
        self.text.setWordWrap(True)
        box.addWidget(self.text)
        box.addSpacing(SPACE_S)
        buttons = QHBoxLayout()
        buttons.setSpacing(SPACE_S)
        self.skip = _button("Skip tour", "ghost")
        buttons.addWidget(self.skip)
        buttons.addStretch(1)
        self.back = _button("‹ Back", "secondary")
        buttons.addWidget(self.back)
        self.next = _button("Next ›", "primary")
        buttons.addWidget(self.next)
        box.addLayout(buttons)
        box.addWidget(_label(KEYS_HINT, "small"), alignment=Qt.AlignmentFlag.AlignHCenter)

    def show_stop(self, stop: Stop, index: int, count: int) -> None:
        """Show ``stop``, the one at ``index`` (from 0) of ``count``, and size to it."""
        self.title.setText(stop.title)
        self.step.setText(step_text(index, count))
        self.text.setText(stop.text)
        self.back.setVisible(index > 0)
        last = index == count - 1
        self.next.setText("Done" if last else "Next ›")
        self.skip.setVisible(not last)
        self.adjustSize()
