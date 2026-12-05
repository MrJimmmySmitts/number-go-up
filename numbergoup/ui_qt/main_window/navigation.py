"""Showing a page in the panels' place: the Taproom, its games, and the routine survey.

:class:`PageNavigation` is the part of the main window that switches between the
Tavern's panels and its pages (:class:`~numbergoup.ui_qt.main_window.pages.TavernPages`
holds them). Leaving the panels saves what's typed and locks the layout first.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from numbergoup.games.cabinets import Cabinet
from numbergoup.ui_qt.arcade.shelf import spec_for

if TYPE_CHECKING:
    from numbergoup.ui_qt.main_window.pages import Page, TavernPages


class PageNavigation:
    """The main window's going to and from its pages (a mixin for it)."""

    pages: TavernPages | None

    if TYPE_CHECKING:  # what it uses from the rest of the window

        def save_pending(self) -> None:
            """Save what's typed (:class:`~numbergoup.ui_qt.main_window.refreshing.Refreshing`)."""

        def set_unlocked(self, on: bool) -> None:
            """Turn Unlock Mode on or off (:mod:`numbergoup.ui_qt.main_window.unlocking`)."""

        def say(self, message: str, *, error: bool = False, seconds: int = 6) -> None:
            """Show ``message`` in the status line (the window itself)."""

        def _refresh_taproom(self) -> None:
            """Show the latest coin and takings (``Refreshing``)."""

    def _open_page(self, page: Page) -> None:
        """Show ``page`` in place of the panels."""
        if self.pages is None:
            return
        self.save_pending()
        self.set_unlocked(False)
        self.pages.show_page(page)

    @property
    def taproom_open(self) -> bool:
        """Return whether the Taproom's page is showing in place of the panels."""
        return self.pages is not None and self.pages.taproom_open

    def open_taproom(self) -> None:
        """Show the full Taproom page in place of the Tavern's panels."""
        if self.pages is not None:
            self._open_page(self.pages.taproom)

    def close_taproom(self) -> None:
        """Go back from the Taproom (or one of its games) to the Tavern's panels."""
        if self.pages is not None and self.pages.show_panels():
            self._refresh_taproom()

    @property
    def game_open(self) -> bool:
        """Return whether a game's page (an arcade game's, or the Garden Shed) is showing."""
        return self.pages is not None and self.pages.game_open

    def open_game(self, cabinet: Cabinet) -> None:
        """Show ``cabinet``'s game in place of the Tavern's panels (if it's been built)."""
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

    def close_game(self) -> None:
        """Go back from a game to the Taproom."""
        if self.game_open:
            self.open_taproom()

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
        """Go back from the routine survey to the Tavern's panels."""
        if self.survey_open:
            self.close_taproom()
