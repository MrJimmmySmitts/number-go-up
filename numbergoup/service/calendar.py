"""The calendar: each day's events and notes, the duties due, the tasks done and the journal.

Events and day notes are your own, added, changed and deleted here. Everything
else is read from the tasks and the journal: the calendar shows them, it
doesn't store them.
"""

from __future__ import annotations

from datetime import date, timedelta

from numbergoup.domain.calendar import CalendarDay, month_dates
from numbergoup.domain.dated import due_dates
from numbergoup.domain.day_notes import DayNote, clean_day_note
from numbergoup.domain.errors import UserError
from numbergoup.domain.events import Event, clean_event
from numbergoup.domain.schedule import weekday_bit
from numbergoup.domain.tasks import Task, TaskKind
from numbergoup.service.hub import TOPIC_EVENTS, Hub
from numbergoup.storage.day_notes import DayNoteStore
from numbergoup.storage.events import EventStore
from numbergoup.storage.journal import JournalStore
from numbergoup.storage.logs import LogStore
from numbergoup.storage.tasks import TaskStore

UPCOMING_DAYS = 14
"""How many days, from today, the calendar's Coming up list looks ahead."""


class CalendarService:
    """Reads the calendar's days, and adds, changes and deletes your events and notes."""

    def __init__(self, hub: Hub) -> None:
        """Work with ``hub``."""
        self._hub = hub
        self._events = EventStore(hub.database)
        self._notes = DayNoteStore(hub.database)
        self._tasks = TaskStore(hub.database)
        self._logs = LogStore(hub.database)
        self._journal = JournalStore(hub.database)

    def days(self, first: date, last: date) -> list[CalendarDay]:
        """Return each day from ``first`` to ``last`` (both included), with what's on it."""
        if last < first:
            return []
        today = self._hub.today()
        tasks = self._tasks.all_tasks()
        done: dict[date, list[int]] = {}
        for task_id, day in self._logs.logged_between(first, last):
            task = tasks.get(task_id)
            if task is not None and task.kind is TaskKind.NORMAL:
                done.setdefault(day, []).append(task_id)
        events: dict[date, list[Event]] = {}
        for event in self._events.between(first, last):
            events.setdefault(event.day, []).append(event)
        notes: dict[date, list[DayNote]] = {}
        for note in self._notes.between(first, last):
            notes.setdefault(note.day, []).append(note)
        duties = [task for task in self._tasks.tasks() if task.is_scheduled]
        dated = {
            task.id: set(due_dates(task.month_day, task.month, first, last))
            for task in duties
            if task.is_dated
        }
        bullets = self._journal.journal_counts()
        found = []
        for ordinal in range(first.toordinal(), last.toordinal() + 1):
            day = date.fromordinal(ordinal)
            done_ids = done.get(day, [])
            due = (
                tuple(
                    task.title
                    for task in duties
                    if _due_on(task, day, dated) and task.id not in done_ids
                )
                if day >= today
                else ()
            )
            found.append(
                CalendarDay(
                    day=day,
                    events=tuple(events.get(day, ())),
                    notes=tuple(notes.get(day, ())),
                    due=due,
                    done=tuple(tasks[task_id].title for task_id in done_ids),
                    bullets=bullets.get(day, 0),
                )
            )
        return found

    def month(self, first: date) -> list[CalendarDay]:
        """Return the six weeks shown for ``first``'s month."""
        dates = month_dates(first)
        return self.days(dates[0], dates[-1])

    def on(self, day: date) -> CalendarDay:
        """Return what's on ``day``."""
        return self.days(day, day)[0]

    def upcoming(self, days: int = UPCOMING_DAYS) -> list[CalendarDay]:
        """Return the days from today, ``days`` of them, that have an event or a note."""
        today = self._hub.today()
        return [day for day in self.days(today, today + timedelta(days=days - 1)) if day.planned]

    def add_event(self, day: date, title: str, time: str = "") -> Event:
        """Put an event on ``day``, at ``time`` as typed (empty for all day)."""
        clean_title, clean_time = clean_event(title, time)
        event = self._events.insert(day, clean_time, clean_title)
        self._hub.notify(TOPIC_EVENTS)
        return event

    def change_event(self, event_id: int, day: date, title: str, time: str = "") -> Event:
        """Change an event's day, title and time."""
        if self._events.event(event_id) is None:
            raise UserError("That event no longer exists.")
        clean_title, clean_time = clean_event(title, time)
        self._events.update(event_id, day, clean_time, clean_title)
        self._hub.notify(TOPIC_EVENTS)
        changed = self._events.event(event_id)
        assert changed is not None
        return changed

    def delete_event(self, event_id: int) -> Event:
        """Take an event off the calendar; return it as it was."""
        event = self._events.event(event_id)
        if event is None:
            raise UserError("That event no longer exists.")
        self._events.delete(event_id)
        self._hub.notify(TOPIC_EVENTS)
        return event

    # ----- day notes -----

    def _note(self, note_id: int) -> DayNote:
        note = self._notes.note(note_id)
        if note is None:
            raise UserError("That note no longer exists.")
        return note

    def add_note(self, day: date, text: str) -> DayNote:
        """Write a note on ``day``, after its others."""
        clean = clean_day_note(text)
        last = self._notes.last_position(day)
        note = self._notes.insert(day, clean, 1.0 if last is None else last + 1.0)
        self._hub.notify(TOPIC_EVENTS)
        return note

    def change_note(self, note_id: int, text: str) -> DayNote:
        """Change what a note says."""
        self._note(note_id)
        self._notes.update(note_id, clean_day_note(text))
        self._hub.notify(TOPIC_EVENTS)
        return self._note(note_id)

    def delete_note(self, note_id: int) -> DayNote:
        """Take a note off its day; return it as it was."""
        note = self._note(note_id)
        self._notes.delete(note_id)
        self._hub.notify(TOPIC_EVENTS)
        return note


def _due_on(task: Task, day: date, dated: dict[int, set[date]]) -> bool:
    """Return whether ``task`` is due on ``day``: its weekday, or its date (from ``dated``)."""
    if task.is_dated:
        return day in dated.get(task.id, set())
    return bool(task.weekdays & weekday_bit(day))
