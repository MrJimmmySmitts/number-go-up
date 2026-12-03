"""Today's challenges (Qt): a few random tasks from the wider catalogue."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from numbergoup.ui_qt.gallery.scroller import Gallery
from numbergoup.ui_qt.gallery.task_card import TaskCard
from numbergoup.ui_qt.style import set_kind

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import ChallengeHost

ALL_DONE = "Every challenge done today! New picks at midnight."


class ChallengeStrip(QFrame):
    """Today's challenges as a sideways-scrolling row of cards, with a button for a new set."""

    def __init__(self, host: ChallengeHost, parent: QWidget | None = None) -> None:
        """Build the strip; call :meth:`refresh` after tasks change."""
        super().__init__(parent)
        self.host = host
        self.book = host.book
        self.setObjectName("card")
        self.gallery = Gallery()  # made first: the arrow buttons scroll it
        box = QVBoxLayout(self)
        box.setContentsMargins(18, 12, 18, 12)
        box.setSpacing(8)
        top = QHBoxLayout()
        top.setSpacing(8)
        heading = QLabel("Challenges")
        heading.setObjectName("heading")
        top.addWidget(heading)
        self._subtitle = QLabel("")
        self._subtitle.setObjectName("faint")
        top.addWidget(self._subtitle)
        top.addStretch(1)
        reroll = QPushButton("⟳ New set")
        set_kind(reroll, kind="secondary", size="small")
        reroll.clicked.connect(lambda _checked=False: self._reroll())
        top.addWidget(reroll)
        for text, step in (("‹", -1), ("›", 1)):
            arrow = QPushButton(text)
            set_kind(arrow, kind="arrow")
            arrow.clicked.connect(lambda _checked=False, step=step: self.gallery.page(step))
            top.addWidget(arrow)
        box.addLayout(top)
        box.addWidget(self.gallery, 1)
        self.refresh()

    def fit_to(self, *, short: bool, narrow: bool) -> None:
        """Show the compact form when the panel is one row tall or one column wide."""
        del short  # the cards are one row anyway
        self._subtitle.setVisible(not narrow)

    def cards(self) -> list[TaskCard]:
        """Return the cards showing now."""
        return [w for w in self.gallery.widgets() if isinstance(w, TaskCard)]

    def refresh(self) -> None:
        """Redraw today's challenges, keeping the scroll position."""
        position = self.gallery.left
        self.gallery.clear()
        picks = self.book.challenges.today()
        # Finished challenges leave the strip; Records lists them (with undo).
        states = [state for state in picks if not state.done_today]
        done = len(picks) - len(states)
        self._subtitle.setText(
            f"{done} of {len(picks)} done  ·  new picks at midnight"
            if done
            else "today's picks  ·  new ones at midnight"
        )
        for state in states:
            self.gallery.add(TaskCard(self.host, state, gallery=self.gallery))
        if picks and not states:
            message = QLabel(ALL_DONE)
            message.setObjectName("faint")
            self.gallery.add(message, card=False)
        QTimer.singleShot(0, self.gallery, lambda: self.gallery.set_left(position))

    def _reroll(self) -> None:
        if self.host.call(self.book.challenges.reroll) is not None:
            self.host.say("A new set of challenges has been dealt.")
