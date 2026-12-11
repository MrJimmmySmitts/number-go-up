"""The pages that take the panels' place: the games, the routine survey, the calendar, a quest."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QSize
from PySide6.QtWidgets import QStackedWidget, QWidget

from numbergoup.ui_qt.arcade.page import ArcadePage
from numbergoup.ui_qt.calendar.page import CalendarPage
from numbergoup.ui_qt.quest_board.page import QuestPage
from numbergoup.ui_qt.routine.survey import SurveyPage
from numbergoup.ui_qt.shed.page import ShedPage
from numbergoup.ui_qt.square.grid import SquareGrid, SquareView
from numbergoup.ui_qt.transitions import changing

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import PagesHost

Page = ArcadePage | ShedPage | SurveyPage | CalendarPage | QuestPage


class SquarePages(QStackedWidget):
    """The panels' grid first, then a page for each place it can give way to."""

    def __init__(self, host: PagesHost, grid: SquareGrid) -> None:
        """Show ``grid``, with the other pages ready behind it."""
        super().__init__()
        self.addWidget(SquareView(grid))
        self.game = ArcadePage(host)
        """An arcade game's page."""
        self.shed = ShedPage(host)
        self.survey = SurveyPage(host)
        self.calendar = CalendarPage(host)
        """The full calendar."""
        self.quest = QuestPage(host)
        """A quest from the Quest Board."""
        for page in (self.game, self.shed, self.survey, self.calendar, self.quest):
            self.addWidget(page)
        self.currentChanged.connect(lambda _index: self.updateGeometry())

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt's name
        """Return the page on show's smallest size, not the largest of every page.

        A stack normally asks for room for all its pages, so the full calendar (which
        needs the most) would keep the window wide even while the panels show.
        """
        current = self.currentWidget()
        return current.minimumSizeHint() if current is not None else super().minimumSizeHint()

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt's name
        """Return the page on show's size."""
        current = self.currentWidget()
        return current.sizeHint() if current is not None else super().sizeHint()

    def showing(self, page: QWidget) -> bool:
        """Return whether ``page`` is the one showing."""
        return self.currentWidget() is page

    @property
    def game_open(self) -> bool:
        """Return whether a game's page (an arcade game's, or the Greenhouse) is showing."""
        return self.showing(self.game) or self.showing(self.shed)

    @property
    def calendar_open(self) -> bool:
        """Return whether the full calendar's page is showing."""
        return self.showing(self.calendar)

    @property
    def panels_showing(self) -> bool:
        """Return whether the panels are showing (no page in their place)."""
        return self.currentIndex() == 0

    @property
    def quest_open(self) -> bool:
        """Return whether a quest's page is showing."""
        return self.showing(self.quest)

    @property
    def survey_open(self) -> bool:
        """Return whether the routine survey's page is showing."""
        return self.showing(self.survey)

    def show_page(self, page: Page) -> None:
        """Show ``page`` in place of the panels."""
        self._leave_game(page)
        with changing(self):
            self.setCurrentWidget(page)
            page.opened()

    def show_panels(self) -> bool:
        """Go back to the panels; return whether another page was showing."""
        if self.currentIndex() == 0:
            return False
        self._leave_game()
        with changing(self):
            self.setCurrentIndex(0)
        return True

    def _leave_game(self, going_to: QWidget | None = None) -> None:
        """Stop a game's clock when its page gives way to another."""
        for page in (self.game, self.shed):
            if self.showing(page) and going_to is not page:
                page.closing()
