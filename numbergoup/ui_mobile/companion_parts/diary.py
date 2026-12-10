"""The Calendar tab's actions: what's coming up, a month, a day, and its events and notes.

:class:`Diary` is the part of the companion the phone's Calendar uses. Each
change asks for a sync, so an event added on the phone reaches the computer.
"""

from __future__ import annotations

from datetime import date

from numbergoup.domain.calendar import CalendarDay
from numbergoup.domain.day_notes import DayNote
from numbergoup.domain.events import Event
from numbergoup.ui_mobile.companion_parts.open_profile import OpenProfile


class Diary(OpenProfile):
    """The companion's calendar actions (a part of it)."""

    def day_today(self) -> date:
        """Return the open profile's today (its clock, not the phone's)."""
        return self._with_book(lambda book: book.today())

    def upcoming(self) -> list[CalendarDay]:
        """Return the next two weeks' days that have an event or a note."""
        return self._with_book(lambda book: book.calendar.upcoming())

    def calendar_month(self, first: date) -> list[CalendarDay]:
        """Return the weeks around ``first``'s month, a day at a time."""
        return self._with_book(lambda book: book.calendar.month(first))

    def calendar_day(self, day: date) -> CalendarDay:
        """Return what's on ``day``."""
        return self._with_book(lambda book: book.calendar.on(day))

    def add_event(self, day: date, title: str, time: str = "") -> Event:
        """Put an event on ``day``, at ``time`` as typed (empty for all day)."""
        return self._change(lambda book: book.calendar.add_event(day, title, time))

    def change_event(self, event_id: int, day: date, title: str, time: str = "") -> Event:
        """Change an event's day, title and time."""
        return self._change(lambda book: book.calendar.change_event(event_id, day, title, time))

    def delete_event(self, event_id: int) -> Event:
        """Take an event off the calendar; return it as it was."""
        return self._change(lambda book: book.calendar.delete_event(event_id))

    def add_day_note(self, day: date, text: str) -> DayNote:
        """Write a note on ``day``, after its others."""
        return self._change(lambda book: book.calendar.add_note(day, text))

    def change_day_note(self, note_id: int, text: str) -> DayNote:
        """Change a day note's text."""
        return self._change(lambda book: book.calendar.change_note(note_id, text))

    def delete_day_note(self, note_id: int) -> DayNote:
        """Take a note off its day; return it as it was."""
        return self._change(lambda book: book.calendar.delete_note(note_id))
