"""Showing a page in the panels' place: a game, the routine survey, the full calendar, a quest.

:class:`PageNavigation` is the part of the main window that switches between the
Town Square's panels and its pages (:class:`~numbergoup.ui_qt.main_window.pages.SquarePages`
holds them). Leaving the panels saves what's typed and locks the layout first.
"""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from numbergoup.domain.errors import UserError
from numbergoup.games.cabinets import Cabinet
from numbergoup.shelf import spec_for

if TYPE_CHECKING:
    from numbergoup.ui_qt.main_window.pages import Page, SquarePages


class PageNavigation:
    """The main window's going to and from its pages (a mixin for it)."""

    pages: SquarePages | None

    if TYPE_CHECKING:  # what it uses from the rest of the window

        def save_pending(self) -> None:
            """Save what's typed (:class:`~numbergoup.ui_qt.main_window.refreshing.Refreshing`)."""

        def set_unlocked(self, on: bool) -> None:
            """Turn Unlock Mode on or off (:mod:`numbergoup.ui_qt.main_window.unlocking`)."""

        def say(self, message: str, *, error: bool = False, seconds: int = 6) -> None:
            """Show ``message`` in the status line (the window itself)."""

        def _refresh_quests(self) -> None:
            """Show the latest coin and records (``Refreshing``)."""

        def catch_up_panels(self) -> None:
            """Redraw panels that missed changes behind a page (``Refreshing``)."""

    def _open_page(self, page: Page) -> None:
        """Show ``page`` in place of the panels."""
        if self.pages is None:
            return
        self.save_pending()
        self.set_unlocked(False)
        self.pages.show_page(page)

    def close_page(self) -> None:
        """Go back from whatever page is showing to the Town Square's panels."""
        if self.pages is not None and self.pages.show_panels():
            self.catch_up_panels()
            self._refresh_quests()

    @property
    def game_open(self) -> bool:
        """Return whether a game's page (an arcade game's, or the Greenhouse) is showing."""
        return self.pages is not None and self.pages.game_open

    def open_game(self, cabinet: Cabinet) -> None:
        """Show ``cabinet``'s game in place of the Town Square's panels (if it's been built)."""
        pages = self.pages
        if cabinet is Cabinet.SHED and pages is not None:
            self._open_page(pages.shed)
            return
        spec = spec_for(cabinet)
        if spec is None or pages is None:
            self.say(f"{cabinet.label} is coming soon.")
            return
        self._open_page(pages.game)
        pages.game.play(spec)
        pages.game.opened()

    def locks_controls_changed(self) -> None:
        """Play Magical Locks, if it's open, with the controls just picked."""
        if self.game_open and self.pages is not None:
            self.pages.game.controls_changed()

    def close_game(self) -> None:
        """Go back from a game to the Town Square's panels."""
        if self.game_open:
            self.close_page()

    @property
    def survey_open(self) -> bool:
        """Return whether the routine survey's page is showing."""
        return self.pages is not None and self.pages.survey_open

    def open_survey(self, key: str | None = None, *, first_run: bool = False) -> None:
        """Show the routine survey (just question ``key``, if given) in place of the panels.

        On a new profile (``first_run``) it can only be answered or skipped.
        """
        if self.pages is None:
            return
        self.pages.survey.start(key, first_run=first_run)
        self._open_page(self.pages.survey)

    def close_survey(self) -> None:
        """Go back from the routine survey to the Town Square's panels."""
        if self.survey_open:
            self.close_page()

    @property
    def calendar_open(self) -> bool:
        """Return whether the full calendar's page is showing."""
        return self.pages is not None and self.pages.calendar_open

    def open_calendar(self, day: date | None = None) -> None:
        """Show the full calendar in place of the panels, on ``day`` (today if not given)."""
        if self.pages is None:
            return
        self.pages.calendar.pick_or_today(day)
        self._open_page(self.pages.calendar)

    def close_calendar(self) -> None:
        """Go back from the full calendar to the Town Square's panels."""
        if self.calendar_open:
            self.close_page()

    @property
    def quest_open(self) -> bool:
        """Return whether a quest's page is showing."""
        return self.pages is not None and self.pages.quest_open

    def open_quest(self, quest_id: int) -> None:
        """Show the Quest Board's quest ``quest_id`` in place of the panels."""
        if self.pages is None:
            return
        try:
            self.pages.quest.show_quest(quest_id)
        except UserError as error:
            self.say(str(error), error=True)
            return
        self._open_page(self.pages.quest)

    def close_quest(self) -> None:
        """Go back from a quest's page to the Town Square's panels."""
        if self.quest_open:
            self.close_page()
