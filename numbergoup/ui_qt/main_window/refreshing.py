"""Keeping the main window up to date: after each change to the profile, and at midnight.

:class:`Refreshing` is the part of the main window that hears the profile's
change notifications and redraws what each one touches (the panels, the open
page, the title bar's summary and the side windows), saves what's typed, and
rolls the window over to a new day. A journal reaching a rarer tier gets its
reward here too.
"""

from __future__ import annotations

import contextlib
import sqlite3
from datetime import date
from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint

from numbergoup.service.hub import (
    TOPIC_ARCADE,
    TOPIC_BUDGET,
    TOPIC_COUNTING,
    TOPIC_EVENTS,
    TOPIC_JOURNAL_XP,
    TOPIC_LICENCE,
    TOPIC_NOTES,
    TOPIC_QUESTS,
    TOPIC_SECRETS,
    TOPIC_TASKS,
)
from numbergoup.ui_qt.main_window.frame import day_summary
from numbergoup.ui_qt.rewards import reward

if TYPE_CHECKING:
    from PySide6.QtWidgets import QWidget
    from sketchkit.palette import Palette

    from numbergoup.service.book import Book
    from numbergoup.sound import SoundPlayer
    from numbergoup.ui_qt.main_window.days import JournalTierWatch
    from numbergoup.ui_qt.main_window.pages import SquarePages
    from numbergoup.ui_qt.main_window.panels import SquarePanels
    from numbergoup.ui_qt.square.title_bar import TitleBar
    from numbergoup.ui_qt.windows.mini import MiniWindow
    from numbergoup.ui_qt.windows.records import RecordsWindow


class Refreshing:
    """The main window's redrawing after changes, and its day rolling over (a mixin for it).

    While a page is in the panels' place, the hidden panels aren't redrawn after each
    change: they're marked behind, and :meth:`catch_up_panels` redraws them once, when
    the page closes. (Ticking steps off a long quest redrew every panel each time.)
    """

    _panels_behind = False
    panels: SquarePanels | None
    pages: SquarePages | None
    title_bar: TitleBar | None
    sounds: SoundPlayer
    _journal_day: date
    _journal_tier: JournalTierWatch

    if TYPE_CHECKING:  # what it uses from the rest of the window

        @property
        def book(self) -> Book:
            """The open profile's services (the window itself)."""
            raise NotImplementedError

        @property
        def colours(self) -> Palette:
            """The current palette (the window itself)."""
            raise NotImplementedError

        @property
        def records(self) -> RecordsWindow | None:
            """The Records window (:mod:`numbergoup.ui_qt.main_window.side_windows`)."""
            raise NotImplementedError

        @property
        def mini(self) -> MiniWindow | None:
            """The Mini view window (:mod:`numbergoup.ui_qt.main_window.side_windows`)."""
            raise NotImplementedError

        def say(self, message: str, *, error: bool = False, seconds: int = 6) -> None:
            """Show ``message`` in the status line (the window itself)."""

        def centralWidget(self) -> QWidget:  # noqa: N802 - Qt's name
            """The window's page (Qt)."""
            raise NotImplementedError

    # ----- after a change -----

    def _on_change(self, topic: str) -> None:
        if topic == TOPIC_TASKS:
            self.refresh(animate=True)
        elif topic == TOPIC_ARCADE:
            self._refresh_quests()
        elif topic == TOPIC_JOURNAL_XP:
            self._journal_changed()
        elif topic == TOPIC_NOTES and self.panels is not None:
            self.panels.notes.refresh_list()
        elif topic == TOPIC_EVENTS:
            self._refresh_calendar()
        elif topic == TOPIC_BUDGET and self.panels is not None:
            self.panels.budget.refresh()
        elif topic == TOPIC_LICENCE and self.panels is not None:
            self.panels.apply_locks()
        elif topic == TOPIC_QUESTS:
            self._refresh_quest_board()
        elif topic in (TOPIC_SECRETS, TOPIC_COUNTING) and self.records is not None:
            self.records.refresh()  # a secret found: shown at once, behind its pop-up
        if self.mini is not None:
            self.mini.changed(topic)

    def _panels_hidden(self) -> bool:
        """Return whether a page hides the panels; if so, note that they're behind."""
        hidden = self.pages is not None and not self.pages.panels_showing
        self._panels_behind = self._panels_behind or hidden
        return hidden

    def catch_up_panels(self) -> None:
        """Redraw the panels if they missed changes while a page hid them."""
        if self._panels_behind and self.panels is not None:
            self._panels_behind = False
            self.panels.refresh(animate=False)
            self.panels.quest_board.refresh()
            self.panels.refresh_main_quest()

    def refresh(self, *, animate: bool = True) -> None:
        """Redraw everything that depends on logged tasks and XP."""
        if self.panels is not None and not self._panels_hidden():
            self.panels.refresh(animate=animate)
        self._render_summary()
        if self.pages is not None and self.pages.survey_open:
            self.pages.survey.refresh()
        if self.pages is not None and self.pages.calendar_open:
            self.pages.calendar.refresh()  # the duties due and tasks done
        self._refresh_quests()
        self._refresh_windows()

    def _journal_changed(self) -> None:
        """Light refresh after bullets change; reward the journal reaching a rarer tier."""
        if self.panels is not None:
            self.panels.strip.refresh(animate=True)
        self._render_summary()
        self._refresh_quests()  # the journal earns coin too
        if self.panels is not None:
            self.panels.journal.update_count()
        if self.pages is not None and self.pages.calendar_open:
            self.pages.calendar.refresh()  # the day's journal mark
        self._refresh_windows()
        rose = self._journal_tier.rose()
        if rose is None:
            return
        state, outcome = rose
        page = self.centralWidget()
        if page is not None and self.panels is not None:
            pill = self.panels.journal.tier_pill
            origin = pill.mapTo(page, QPoint(0, pill.height() + 4))
            reward(page, origin, outcome, self.colours, self.sounds)
        if state.tier is not None and self._journal_tier.tier_rose:
            self.say(f"Journal reached {state.tier.label} today.")

    def _refresh_calendar(self) -> None:
        """Redraw the Calendar panel, and the full calendar if it's showing."""
        if self.panels is not None:
            self.panels.calendar.refresh()
        if self.pages is not None and self.pages.calendar_open:
            self.pages.calendar.refresh()

    def _refresh_quest_board(self) -> None:
        """Redraw the Quest Board panel, the Main Quest's column, and the quest's page."""
        if self.panels is not None and not self._panels_hidden():
            self.panels.quest_board.refresh()
            self.panels.refresh_main_quest()
        if self.pages is not None and self.pages.quest_open:
            self.pages.quest.refresh()

    def _refresh_quests(self) -> None:
        """Show the latest coin (tasks earn it) and the games' records."""
        if self.panels is not None:
            self.panels.side_quests.refresh()
        if self.title_bar is not None:
            with contextlib.suppress(sqlite3.Error):  # shown again at the next change
                self.title_bar.set_coin(self.book.coin.balance())

    def _refresh_windows(self) -> None:
        for window in (self.records, self.mini):
            if window is not None:
                window.refresh()

    def _render_summary(self) -> None:
        if self.title_bar is not None:
            self.title_bar.set_info(day_summary(self.book))

    # ----- saving what's typed -----

    def _save_note(self) -> None:
        if self.panels is not None:
            self.panels.notes.save()

    def save_pending(self) -> None:
        """Save journal bullets and any unsaved note now."""
        if self.panels is not None:
            self._journal_day = self.panels.save_pending()

    def reload_editors(self) -> None:
        """Show the journal and the open note as saved (after the mini window changed them)."""
        if self.panels is not None:
            self.panels.journal.show_entries()
            self.panels.notes.reload()

    # ----- showing a day -----

    def show_journal_day(self, day: date) -> None:
        """Open the journal on ``day`` (from the calendar)."""
        if self.panels is not None:
            self.panels.journal.show_day(day)
            self.panels.journal.editor.setFocus()

    # ----- a new day -----

    def _new_day(self, previous: date, today: date) -> None:
        """Roll over at midnight."""
        if self.panels is not None and self.panels.journal.day == previous:
            self.panels.journal.show_day(today)
        if self.pages is not None and self.pages.calendar.picked == previous:
            self.pages.calendar.pick(today)
        self._refresh_calendar()  # what's coming up starts from the new day
        if self.panels is not None:
            self.panels.budget.follow_today(previous)
        self._journal_tier.reset()
        with contextlib.suppress(OSError, sqlite3.Error):
            self.book.back_up()
        self.refresh(animate=False)
