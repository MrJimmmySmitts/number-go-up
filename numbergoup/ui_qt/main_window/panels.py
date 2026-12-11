"""The Town Square's panels, built together and laid out in a grid.

The Character panel, the journal, notes, Add tasks, the calendar, the budget and the
Quest Board are made once each. The Adventurer's Board and Side Quests can be placed
more than once: a panel is made for each copy the layout places
(:meth:`SquarePanels.make_slot`), and the copies are found in the grid, so one taken
away is gone from here too. The panels the full version adds are view only while it
isn't unlocked (:mod:`numbergoup.ui_qt.licence.locks`).

See :mod:`numbergoup.ui_qt.square`.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import TYPE_CHECKING

from numbergoup.square.layout import Layout, PanelKind, Size
from numbergoup.ui_qt.budget.panel import BudgetPanel
from numbergoup.ui_qt.calendar.panel import CalendarPanel
from numbergoup.ui_qt.character import CharacterStrip
from numbergoup.ui_qt.editors.journal_panel import JournalPanel
from numbergoup.ui_qt.editors.notes_panel import NotesPanel
from numbergoup.ui_qt.gallery.adventurers import AdventurersBoard
from numbergoup.ui_qt.licence.locks import PanelLocks
from numbergoup.ui_qt.quest_board.panel import QuestBoardPanel
from numbergoup.ui_qt.quests.panel import SideQuestsPanel
from numbergoup.ui_qt.routine.panel import RoutinePanel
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
        layout: Layout,
        size_choices: SizeChoices,
        palette: Palette,
    ) -> None:
        """Make the panels ``layout`` places, for ``host``, the journal open on ``journal_day``."""
        self._host = host
        self._choices = size_choices
        self._palette = palette
        self.locks = PanelLocks(host.open_licence)
        self.strip = CharacterStrip(host)
        self.journal = JournalPanel(host, journal_day)
        self.notes = NotesPanel(host)
        self.routine = RoutinePanel(host)
        self.calendar = CalendarPanel(host)
        self.budget = BudgetPanel(host)
        self.quest_board = QuestBoardPanel(host)
        once: dict[PanelKind, QWidget] = {
            PanelKind.STATS: self.strip,
            PanelKind.JOURNAL: self.journal,
            PanelKind.NOTES: self.notes,
            PanelKind.ROUTINE: self.routine,
            PanelKind.CALENDAR: self.calendar,
            PanelKind.BUDGET: self.budget,
            PanelKind.QUEST_BOARD: self.quest_board,
        }
        slots = [
            PanelSlot(kind, kind.key, panel, size_choices, palette) for kind, panel in once.items()
        ]
        slots += [
            self.make_slot(placement.kind, placement.name)
            for placement in layout
            if placement.kind.repeatable
        ]
        self.grid = SquareGrid(slots, palette)
        self.locks.keep_with(self.grid)
        self.apply_locks()

    def apply_locks(self) -> None:
        """Lock the panels the full version adds while it isn't unlocked (and unlock them)."""
        self.locks.apply(self.grid.slots.values(), self._host.book.licence.locked())

    def make_slot(self, kind: PanelKind, name: str) -> PanelSlot:
        """Make a new panel of a repeatable ``kind``, placed as ``name``, in its slot."""
        panel: QWidget
        if kind is PanelKind.BOARD:
            panel = AdventurersBoard(self._host, name)
        elif kind is PanelKind.QUESTS:
            panel = SideQuestsPanel(self._host)
        else:
            raise ValueError(f"{kind.label} is made once, with the window")
        slot = PanelSlot(kind, name, panel, self._choices, self._palette)
        self.locks.apply([slot], self._host.book.licence.locked())
        return slot

    @property
    def boards(self) -> list[AdventurersBoard]:
        """Return every Adventurer's Board, in the order they were placed."""
        return [s.panel for s in self.grid.slots.values() if isinstance(s.panel, AdventurersBoard)]

    @property
    def quests(self) -> list[SideQuestsPanel]:
        """Return every Side Quests panel."""
        return [s.panel for s in self.grid.slots.values() if isinstance(s.panel, SideQuestsPanel)]

    def refresh(self, *, animate: bool) -> None:
        """Redraw the panels that depend on logged tasks and XP (not Side Quests)."""
        self.strip.refresh(animate=animate)
        for board in self.boards:
            board.refresh()
        self.routine.refresh()
        self.calendar.refresh()

    def refresh_main_quest(self) -> None:
        """Redraw the Main Quest's strip on every board that has built its daily view."""
        for board in self.boards:
            board.refresh_main_quest()

    def save_pending(self) -> date:
        """Save journal bullets and any unsaved note now; return the journal's day."""
        self.journal.flush()
        self.notes.save_if_needed()
        return self.journal.day
