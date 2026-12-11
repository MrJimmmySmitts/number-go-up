"""Today's challenges (Qt): a few random tasks from the wider catalogue."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtWidgets import QFrame, QLabel, QPushButton, QVBoxLayout, QWidget

from numbergoup.design import SPACE_L, SPACE_M, SPACE_XL
from numbergoup.ui_qt.gallery.card_grid import CardGrid
from numbergoup.ui_qt.gallery.task_card import CARD_HEIGHT, LEAST_WIDTH, MOST_WIDTH, TaskCard
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.widgets.banner import with_banner

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import ChallengeHost

ALL_DONE = "Every challenge done today! New picks at midnight."
NONE_YET = (
    "Challenges are dealt from your tasks that aren't daily or weekly.\n"
    "Add things you do now and then from the Add tasks panel."
)


class ChallengeStrip(QFrame):
    """Today's challenges as a grid of cards, with a button for a new set."""

    def __init__(self, host: ChallengeHost, parent: QWidget | None = None) -> None:
        """Build the strip; call :meth:`refresh` after tasks change."""
        super().__init__(parent)
        self.host = host
        self.book = host.book
        self.setObjectName("card")
        self.gallery = CardGrid(
            least_width=LEAST_WIDTH, most_width=MOST_WIDTH, card_height=CARD_HEIGHT
        )
        box = QVBoxLayout()
        box.setContentsMargins(SPACE_XL, SPACE_L, SPACE_XL, SPACE_L)
        box.setSpacing(SPACE_M)
        top = with_banner(self, box)
        top.setSpacing(8)
        self._top = top
        heading = QLabel("Challenges")
        heading.setObjectName("heading")
        top.addWidget(heading)
        self._heading = heading
        self._subtitle = QLabel("")
        self._subtitle.setObjectName("small")
        top.addWidget(self._subtitle)
        top.addStretch(1)
        reroll = QPushButton("⟳ New set")
        reroll.setToolTip("Roll for a new set of challenges")
        set_kind(reroll, kind="secondary", size="small")
        reroll.clicked.connect(lambda _checked=False: self._reroll())
        top.addWidget(reroll)
        box.addWidget(self.gallery, 1)
        self.refresh()

    def show_in_heading(self, widget: QWidget) -> None:
        """Show ``widget`` in place of the heading (the Adventurer's Board's view switch)."""
        self._heading.hide()
        self._top.insertWidget(0, widget)

    def fit_to(self, *, short: bool, narrow: bool) -> None:
        """Show the compact form when the panel is one row tall or one column wide."""
        del short  # the cards are one row anyway
        self._subtitle.setVisible(not narrow)

    def cards(self) -> list[TaskCard]:
        """Return the cards showing now."""
        return [w for w in self.gallery.widgets() if isinstance(w, TaskCard)]

    def refresh(self) -> None:
        """Redraw today's challenges, staying on the same page."""
        page = self.gallery.current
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
            self.gallery.add(TaskCard(self.host, state))
        if not states:
            message = QLabel(ALL_DONE if picks else NONE_YET)
            message.setObjectName("small")
            self.gallery.add(message, card=False)
        self.gallery.show_page(page)

    def _reroll(self) -> None:
        if self.host.call(self.book.challenges.reroll) is not None:
            self.host.sounds.play("dice")
            self.host.say("A new set of challenges has been dealt.")
