"""The Town Square's panels, built together and laid out in a grid.

Every panel is made once, with the window: the Character panel, the Bounty Board,
the journal, notes, Side Quests, the calendar, the budget and the Quest Board. One
the layout doesn't place is hidden, and shows again when Add panel puts it back.
The panels the full version adds are view only while it isn't unlocked
(:mod:`numbergoup.ui_qt.licence.locks`).

See :mod:`numbergoup.ui_qt.square`.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import TYPE_CHECKING

from numbergoup.square.layout import PanelKind, Size
from numbergoup.ui_qt.bounty.board import BountyBoard
from numbergoup.ui_qt.budget.panel import BudgetPanel
from numbergoup.ui_qt.calendar.panel import CalendarPanel
from numbergoup.ui_qt.character import CharacterStrip
from numbergoup.ui_qt.editors.journal_panel import JournalPanel
from numbergoup.ui_qt.editors.notes_panel import NotesPanel
from numbergoup.ui_qt.licence.locks import PanelLocks
from numbergoup.ui_qt.quest_board.panel import QuestBoardPanel
from numbergoup.ui_qt.quests.panel import SideQuestsPanel
from numbergoup.ui_qt.square.grid import SquareGrid
from numbergoup.ui_qt.square.slot import PanelSlot

if TYPE_CHECKING:
    from PySide6.QtWidgets import QWidget
    from sketchkit.palette import Palette

    from numbergoup.ui_qt.host import PanelsHost

SizeChoices = Callable[[str], list[tuple[Size, bool]]]


class SquarePanels:
    """Every panel in The Town Square, and the grid that holds them."""

    def __init__(
        self,
        host: PanelsHost,
        journal_day: date,
        size_choices: SizeChoices,
        palette: Palette,
    ) -> None:
        """Make every panel, for ``host``, the journal open on ``journal_day``."""
        self._host = host
        self.locks = PanelLocks(host.open_licence)
        self.strip = CharacterStrip(host)
        self.journal = JournalPanel(host, journal_day)
        self.notes = NotesPanel(host)
        self.calendar = CalendarPanel(host)
        self.budget = BudgetPanel(host)
        self.quest_board = QuestBoardPanel(host)
        self.board = BountyBoard(host)
        self.side_quests = SideQuestsPanel(host)
        panels: dict[PanelKind, QWidget] = {
            PanelKind.STATS: self.strip,
            PanelKind.BOARD: self.board,
            PanelKind.JOURNAL: self.journal,
            PanelKind.NOTES: self.notes,
            PanelKind.QUESTS: self.side_quests,
            PanelKind.CALENDAR: self.calendar,
            PanelKind.BUDGET: self.budget,
            PanelKind.QUEST_BOARD: self.quest_board,
        }
        slots = [
            PanelSlot(kind, kind.key, panel, size_choices, palette)
            for kind, panel in panels.items()
        ]
        self.grid = SquareGrid(slots, palette)
        self.locks.keep_with(self.grid)
        self.apply_locks()

    def apply_locks(self) -> None:
        """Lock the panels the full version adds while it isn't unlocked (and unlock them)."""
        self.locks.apply(self.grid.slots.values(), self._host.book.licence.locked())

    def refresh(self, *, animate: bool) -> None:
        """Redraw the panels that depend on logged tasks and XP (not Side Quests)."""
        self.strip.refresh(animate=animate)
        self.board.refresh()
        self.calendar.refresh()

    def refresh_main_quest(self) -> None:
        """Redraw the Bounty Board's Main Quest column."""
        self.board.refresh_main_quest()

    def save_pending(self) -> date:
        """Save journal bullets and any unsaved note now; return the journal's day."""
        self.journal.flush()
        self.notes.save_if_needed()
        return self.journal.day
