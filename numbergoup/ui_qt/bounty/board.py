"""The Bounty Board panel (Qt): the Main Quest or challenges, the task list and the tools.

It's the one place for tasks, in three columns: the Dailies or Weeklies on the
left, the Main Quest's current milestone (or today's challenges) in the middle,
and the tools for finding and adding tasks on the right. Which columns show
depends on the width it has: under two cards' width only the task list shows,
then the quest column joins it, and with room for the tools as well all three
show.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from numbergoup.design import SPACE_L, SPACE_M, SPACE_XL
from numbergoup.ui_qt.bounty.quest_column import QuestColumn
from numbergoup.ui_qt.bounty.task_list import TaskList
from numbergoup.ui_qt.bounty.tools import ToolsColumn
from numbergoup.ui_qt.gallery.task_card import LEAST_WIDTH
from numbergoup.ui_qt.widgets.banner import with_banner

if TYPE_CHECKING:
    from numbergoup.ui_qt.gallery.task_card import TaskCard
    from numbergoup.ui_qt.host import BoardHost

TITLE = "Bounty Board"
TOOLS_WIDTH = 22 * 8
"""About as wide as the tools column needs (on the 8 px grid)."""
TWO_COLUMNS = 2 * LEAST_WIDTH
"""The narrowest the board is with the quest column beside the task list."""
THREE_COLUMNS = TWO_COLUMNS + TOOLS_WIDTH
"""The narrowest the board is with the tools showing too."""


class BountyBoard(QFrame):
    """The Bounty Board: three columns of tasks and quests; :meth:`refresh` redraws them."""

    def __init__(self, host: BoardHost, parent: QWidget | None = None) -> None:
        """Build the board."""
        super().__init__(parent)
        self.host = host
        self.setObjectName("card")
        box = QVBoxLayout()
        box.setContentsMargins(SPACE_XL, SPACE_L, SPACE_XL, SPACE_L)
        box.setSpacing(SPACE_M)
        top = with_banner(self, box)
        heading = QLabel(TITLE)
        heading.setObjectName("heading")
        heading.setToolTip(
            "Every task in one place: your dailies and weeklies, the Main Quest or today's "
            "challenges, and the tools to find and add more."
        )
        top.addWidget(heading)
        top.addStretch(1)
        columns = QHBoxLayout()
        columns.setSpacing(SPACE_XL)
        self.quest = QuestColumn(host)
        self.tasks = TaskList(host)
        self.tools = ToolsColumn(host, self.tasks)
        for column in (self.quest, self.tasks):  # the stretch shares the width, not their words
            column.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        columns.addWidget(self.tasks, 6)
        columns.addWidget(self.quest, 5)
        columns.addWidget(self.tools, 0)  # as wide as its buttons need
        box.addLayout(columns, 1)
        self.columns = 3

    def cards(self) -> list[TaskCard]:
        """Return the task cards showing now: the list's, then the challenges' (if shown)."""
        shown = self.quest.cards() if self.quest.isVisibleTo(self) else []
        return [*self.tasks.cards(), *shown]

    def refresh(self) -> None:
        """Redraw every column from the current data."""
        self.quest.refresh()
        self.tasks.refresh()
        self.tools.refresh()

    def refresh_main_quest(self) -> None:
        """Redraw the quest column (the Main Quest changed)."""
        self.quest.refresh()

    def fit_to(self, *, short: bool, narrow: bool) -> None:
        """Fit the panel's size in the grid; the width decides the columns (see resizing)."""
        del short, narrow  # the columns follow the width itself, in resizeEvent

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt's name
        """Show as many columns as the width has room for."""
        super().resizeEvent(event)
        self.fit_width(event.size().width())

    def fit_width(self, width: int) -> None:
        """Show the columns a board ``width`` pixels wide has room for."""
        self.columns = 3 if width >= THREE_COLUMNS else 2 if width >= TWO_COLUMNS else 1
        self.quest.setVisible(self.columns >= 2)
        self.tools.setVisible(self.columns == 3)
