"""The mini window's other pages: the Town Square's own panels, in their compact form.

Notes, the journal, the calendar's Coming up, the Quest Board and the Coffers are the
same panels as on the Town Square, told they are narrow (their ``fit_to``), so they
behave the same in both. They talk to :class:`MiniPanelHost`: its messages show in
the mini window, its dialogs open over it, and what needs the full window (the full
calendar, a quest's page) goes back to full view first. A quest clicked on the Quest
Board opens as a checklist in the page itself
(:class:`~numbergoup.ui_qt.quest_board.checklist.QuestChecklist`); its **Full page**
button is the way to the quest's page. A page the full version adds
shows how to unlock it while it's locked.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, TypeVar

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QPushButton, QVBoxLayout, QWidget

from numbergoup.design import SPACE_L, SPACE_M
from numbergoup.ui_qt.budget.panel import BudgetPanel
from numbergoup.ui_qt.calendar.panel import CalendarPanel
from numbergoup.ui_qt.editors.journal_panel import JournalPanel
from numbergoup.ui_qt.editors.notes_panel import NotesPanel
from numbergoup.ui_qt.quest_board.checklist import QuestChecklist
from numbergoup.ui_qt.quest_board.panel import QuestBoardPanel
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.windows.mini_parts import note
from numbergoup.ui_qt.windows.mini_tabs import CALENDAR, COFFERS, JOURNAL, NOTES, QUEST_BOARD
from numbergoup.wording.licence import LOCKED_TIP, locked_text

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import date

    from sketchkit.palette import Palette

    from numbergoup.licensing import Feature
    from numbergoup.service.book import Book
    from numbergoup.sound import SoundPlayer
    from numbergoup.ui_qt.host import MiniHost

T = TypeVar("T")


class MiniPanelHost:
    """What the panels in the mini window talk to, in place of the full window."""

    def __init__(self, host: MiniHost, window: QWidget, say: Callable[[str, bool], None]) -> None:
        """Serve the panels in ``window``; ``say`` shows a message there (and if it's an error)."""
        self._host = host
        self._window = window
        self._say = say

    @property
    def book(self) -> Book:
        """The open profile's book."""
        return self._host.book

    @property
    def colours(self) -> Palette:
        """The current palette."""
        return self._host.colours

    @property
    def sounds(self) -> SoundPlayer:
        """The app's sounds, for what a ticked quest step earns."""
        return self._host.sounds

    def dialog_parent(self) -> QWidget:
        """Open dialogs over the mini window."""
        return self._window

    def say(self, message: str, *, error: bool = False, seconds: int = 6) -> None:
        """Show ``message`` in the mini window."""
        del seconds  # the mini window keeps its messages for its own time
        self._say(message, error)

    def call(self, operation: Callable[..., T], *args: Any) -> T | None:
        """Run ``operation``, saying what went wrong if it fails (as the full window does)."""
        return self._host.call(operation, *args)

    def open_calendar(self, day: date | None = None) -> None:
        """Go back to full view, showing the full calendar on ``day``."""
        self._host.close_mini()
        self._host.open_calendar(day)

    def close_calendar(self) -> None:
        """Nothing to close: the full calendar is never in the mini window."""

    def open_quest(self, quest_id: int) -> None:
        """Go back to full view, showing the quest ``quest_id``."""
        self._host.close_mini()
        self._host.open_quest(quest_id)

    def close_quest(self) -> None:
        """Nothing to close: a quest's page is never in the mini window."""


def make_page(key: str, host: MiniPanelHost) -> QWidget:
    """Build the panel for page ``key``, in its compact form."""
    panel: QWidget
    if key == NOTES:
        panel = NotesPanel(host)
    elif key == JOURNAL:
        panel = JournalPanel(host, host.book.today())
    elif key == CALENDAR:
        panel = CalendarPanel(host)
    elif key == QUEST_BOARD:
        panel = QuestBoardPanel(host, checklist=QuestChecklist(host))
    elif key == COFFERS:
        panel = BudgetPanel(host)
    else:
        message = f"No mini page called {key!r}"
        raise ValueError(message)
    panel.fit_to(short=False, narrow=True)  # type: ignore[attr-defined]  # every one has it
    return panel


def locked_page(feature: Feature, open_licence: Callable[[], None]) -> QWidget:
    """A page saying ``feature`` is part of the full version, with a way to unlock it."""
    page = QFrame()
    page.setObjectName("card")
    box = QVBoxLayout(page)
    box.setContentsMargins(SPACE_L, SPACE_L, SPACE_L, SPACE_L)
    box.setSpacing(SPACE_M)
    box.addStretch(1)
    title = QLabel(f"🔒  {locked_text(feature)}")
    title.setObjectName("heading")
    title.setWordWrap(True)
    title.setAlignment(Qt.AlignmentFlag.AlignHCenter)
    box.addWidget(title)
    words = note(LOCKED_TIP)
    words.setAlignment(Qt.AlignmentFlag.AlignHCenter)
    box.addWidget(words)
    unlock = QPushButton("Unlock…")
    set_kind(unlock, kind="primary")
    unlock.clicked.connect(lambda _checked=False: open_licence())
    box.addWidget(unlock, 0, Qt.AlignmentFlag.AlignHCenter)
    box.addStretch(2)
    return page
