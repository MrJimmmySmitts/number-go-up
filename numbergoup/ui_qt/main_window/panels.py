"""The Town Square's panels, built together and laid out in a grid.

See :mod:`numbergoup.ui_qt.square`.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING

from numbergoup.square import PanelKind, Size
from numbergoup.ui_qt.character import CharacterStrip
from numbergoup.ui_qt.editors.journal_panel import JournalPanel
from numbergoup.ui_qt.editors.notes_panel import NotesPanel
from numbergoup.ui_qt.gallery.board import GalleryBoard
from numbergoup.ui_qt.gallery.challenges import ChallengeStrip
from numbergoup.ui_qt.quests.panel import SideQuestsPanel
from numbergoup.ui_qt.routine.panel import RoutinePanel
from numbergoup.ui_qt.square.grid import SquareGrid
from numbergoup.ui_qt.square.slot import PanelSlot

if TYPE_CHECKING:
    from PySide6.QtWidgets import QWidget
    from sketchkit.palette import Palette

    from numbergoup.ui_qt.host import PanelsHost


@dataclass
class SquarePanels:
    """Every panel in The Town Square, and the grid that holds them."""

    strip: CharacterStrip
    boards: list[GalleryBoard | ChallengeStrip]
    """Daily tasks, weekly duties and challenges, in that order."""
    journal: JournalPanel
    notes: NotesPanel
    quests: SideQuestsPanel
    routine: RoutinePanel
    grid: SquareGrid

    @classmethod
    def build(
        cls,
        host: PanelsHost,
        journal_day: date,
        size_choices: Callable[[PanelKind], list[tuple[Size, bool]]],
        palette: Palette,
    ) -> SquarePanels:
        """Make every panel for ``host``, the journal open on ``journal_day``."""
        strip = CharacterStrip(host)
        boards: list[GalleryBoard | ChallengeStrip] = [
            GalleryBoard(host, GalleryBoard.DAILY),
            GalleryBoard(host, GalleryBoard.DUTIES),
            ChallengeStrip(host),
        ]
        journal = JournalPanel(host, journal_day)
        notes = NotesPanel(host)
        quests = SideQuestsPanel(host)
        routine = RoutinePanel(host)
        panels: dict[PanelKind, QWidget] = {
            PanelKind.STATS: strip,
            PanelKind.QUESTS: quests,
            PanelKind.ROUTINE: routine,
            PanelKind.DAILY: boards[0],
            PanelKind.DUTIES: boards[1],
            PanelKind.CHALLENGES: boards[2],
            PanelKind.JOURNAL: journal,
            PanelKind.NOTES: notes,
        }
        grid = SquareGrid(
            (PanelSlot(kind, panel, size_choices, palette) for kind, panel in panels.items()),
            palette,
        )
        return cls(strip, boards, journal, notes, quests, routine, grid)

    def refresh(self, *, animate: bool) -> None:
        """Redraw the panels that depend on logged tasks and XP (not Side Quests)."""
        self.strip.refresh(animate=animate)
        for board in self.boards:
            board.refresh()
        self.routine.refresh()

    def save_pending(self) -> date:
        """Save journal bullets and any unsaved note now; return the journal's day."""
        self.journal.flush()
        self.notes.save_if_needed()
        return self.journal.day
