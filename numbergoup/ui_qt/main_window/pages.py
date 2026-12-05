"""The pages that take the panels' place: the Taproom, its games and the routine survey."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtWidgets import QStackedWidget, QWidget

from numbergoup.ui_qt.arcade.page import ArcadePage
from numbergoup.ui_qt.games.taproom.page import TaproomPage
from numbergoup.ui_qt.routine.survey import SurveyPage
from numbergoup.ui_qt.shed.page import ShedPage
from numbergoup.ui_qt.tavern.grid import TavernGrid, TavernView

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import PagesHost

Page = TaproomPage | ArcadePage | ShedPage | SurveyPage


class TavernPages(QStackedWidget):
    """The panels' grid first, then a page for each place it can give way to."""

    def __init__(self, host: PagesHost, grid: TavernGrid) -> None:
        """Show ``grid``, with the other pages ready behind it."""
        super().__init__()
        self.addWidget(TavernView(grid))
        self.taproom = TaproomPage(host)
        self.game = ArcadePage(host)
        """An arcade game's page."""
        self.shed = ShedPage(host)
        self.survey = SurveyPage(host)
        for page in (self.taproom, self.game, self.shed, self.survey):
            self.addWidget(page)

    def showing(self, page: QWidget) -> bool:
        """Return whether ``page`` is the one showing."""
        return self.currentWidget() is page

    @property
    def taproom_open(self) -> bool:
        """Return whether the Taproom's page is showing."""
        return self.showing(self.taproom)

    @property
    def game_open(self) -> bool:
        """Return whether a game's page (an arcade game's, or the Garden Shed) is showing."""
        return self.showing(self.game) or self.showing(self.shed)

    @property
    def survey_open(self) -> bool:
        """Return whether the routine survey's page is showing."""
        return self.showing(self.survey)

    def show_page(self, page: Page) -> None:
        """Show ``page`` in place of the panels."""
        self._leave_game(page)
        self.setCurrentWidget(page)
        page.opened()

    def show_panels(self) -> bool:
        """Go back to the panels; return whether another page was showing."""
        if self.currentIndex() == 0:
            return False
        self._leave_game()
        self.setCurrentIndex(0)
        return True

    def refresh(self) -> None:
        """Redraw the Taproom's or the survey's page, if it's showing."""
        if self.survey_open:
            self.survey.refresh()
        self.refresh_taproom()

    def refresh_taproom(self) -> None:
        """Redraw the Taproom's page, if it's showing."""
        if self.taproom_open:
            self.taproom.refresh()

    def _leave_game(self, going_to: QWidget | None = None) -> None:
        """Stop a game's clock when its page gives way to another."""
        for page in (self.game, self.shed):
            if self.showing(page) and going_to is not page:
                page.closing()
