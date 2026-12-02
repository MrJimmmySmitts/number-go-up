"""Today's challenges (Qt): a few random tasks from the wider catalogue."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from numbergoup.catalogue import CHALLENGE_COUNT
from numbergoup.ui_qt.gallery.task_card import TaskCard
from numbergoup.ui_qt.style import set_kind

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import ChallengeHost

ALL_DONE = "Every challenge done today! New picks at midnight."


class ChallengeStrip(QFrame):
    """Today's challenges as a row of cards, with a button to deal a new set."""

    def __init__(self, host: ChallengeHost, parent: QWidget | None = None) -> None:
        """Build the strip; call :meth:`refresh` after tasks change."""
        super().__init__(parent)
        self.host = host
        self.book = host.book
        self.setObjectName("card")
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
        box.addLayout(top)
        self._holder = QWidget()
        self._grid = QGridLayout(self._holder)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setSpacing(8)
        for column in range(CHALLENGE_COUNT):
            self._grid.setColumnStretch(column, 1)
        box.addWidget(self._holder, 1)
        self.refresh()

    def cards(self) -> list[TaskCard]:
        """Return the cards showing now."""
        return [w for w in self._holder.findChildren(TaskCard) if not w.isHidden()]

    def refresh(self) -> None:
        """Redraw today's challenges."""
        while self._grid.count():
            item = self._grid.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        picks = self.book.challenges.today()
        # Finished challenges leave the strip; Records lists them (with undo).
        states = [state for state in picks if not state.done_today]
        done = len(picks) - len(states)
        self._subtitle.setText(
            f"{done} of {len(picks)} done  ·  new picks at midnight"
            if done
            else "today's picks  ·  new ones at midnight"
        )
        for column, state in enumerate(states):
            self._grid.addWidget(TaskCard(self.host, state), 0, column)
        if picks and not states:
            message = QLabel(ALL_DONE)
            message.setObjectName("faint")
            self._grid.addWidget(message, 0, 0, 1, CHALLENGE_COUNT)

    def _reroll(self) -> None:
        if self.host.call(self.book.challenges.reroll) is not None:
            self.host.say("A new set of challenges has been dealt.")
