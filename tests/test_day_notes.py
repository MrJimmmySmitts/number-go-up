"""Tests for the calendar's day notes and what's coming up, and day notes syncing.

Also that a profile from before day notes (schema 11) still opens.
"""

from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.domain.budget import Flow
from numbergoup.domain.calendar import CalendarDay, day_label
from numbergoup.domain.day_notes import MAX_DAY_NOTE_LENGTH, clean_day_note
from numbergoup.domain.errors import UserError
from numbergoup.service.book import Book
from numbergoup.service.calendar import UPCOMING_DAYS
from numbergoup.service.hub import TOPIC_EVENTS
from numbergoup.storage.database import Database
from numbergoup.storage.schema import SCHEMA_VERSION
from numbergoup.sync.changes import Change
from numbergoup.sync.handshake import PROTOCOL_VERSION

THURSDAY = date(2026, 12, 10)
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "schema_v11.sql"


class DayNoteTextTests(unittest.TestCase):
    def test_notes_are_tidied_and_checked(self) -> None:
        self.assertEqual(clean_day_note("  Book   the vet "), "Book the vet")
        for bad in ("", "   ", "x" * (MAX_DAY_NOTE_LENGTH + 1)):
            with self.assertRaises(UserError, msg=bad):
                clean_day_note(bad)

    def test_days_are_named_from_today(self) -> None:
        self.assertEqual(day_label(THURSDAY, THURSDAY), "Today")
        self.assertEqual(day_label(THURSDAY + timedelta(days=1), THURSDAY), "Tomorrow")
        self.assertEqual(day_label(date(2026, 12, 14), THURSDAY), "Mon 14 Dec")
        self.assertEqual(day_label(date(2026, 12, 9), THURSDAY), "Wed 9 Dec")

    def test_a_day_is_planned_by_its_events_and_notes_only(self) -> None:
        self.assertFalse(CalendarDay(THURSDAY, due=("Bins",), done=("Gym",), bullets=2).planned)


class DayNoteServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.today = THURSDAY
        self.database = Database(Path(self._dir.name) / "book.db")
        self.addCleanup(self.database.close)
        self.book = Book(self.database, clock=lambda: self.today)
        self.heard: list[str] = []
        self.book.subscribe(self.heard.append)
        self.calendar = self.book.calendar

    def texts(self, day: date) -> list[str]:
        return [note.text for note in self.calendar.on(day).notes]

    def test_notes_keep_the_order_they_were_written_in(self) -> None:
        later = date(2027, 3, 1)
        for text in ("Book the vet", "Bring the forms", "Ring Sam"):
            self.calendar.add_note(later, text)
        self.assertEqual(self.texts(later), ["Book the vet", "Bring the forms", "Ring Sam"])
        self.assertIn(TOPIC_EVENTS, self.heard)
        self.assertEqual(self.texts(THURSDAY), [], "on their own day only")

    def test_changing_and_deleting_a_note(self) -> None:
        note = self.calendar.add_note(THURSDAY, "Book the vet")
        changed = self.calendar.change_note(note.id, "  Book the vet for Tuesday ")
        self.assertEqual(changed.text, "Book the vet for Tuesday")
        self.assertEqual(self.calendar.delete_note(note.id).text, "Book the vet for Tuesday")
        self.assertEqual(self.texts(THURSDAY), [])
        for gone in (lambda: self.calendar.change_note(note.id, "x"),
                     lambda: self.calendar.delete_note(note.id)):  # fmt: skip
            with self.assertRaises(UserError):
                gone()

    def test_a_bad_note_changes_nothing(self) -> None:
        note = self.calendar.add_note(THURSDAY, "Book the vet")
        with self.assertRaises(UserError):
            self.calendar.add_note(THURSDAY, "   ")
        with self.assertRaises(UserError):
            self.calendar.change_note(note.id, "x" * (MAX_DAY_NOTE_LENGTH + 1))
        self.assertEqual(self.texts(THURSDAY), ["Book the vet"])

    def test_sql_in_a_note_is_only_text(self) -> None:
        text = "Robert'); DROP TABLE day_notes; --"
        self.calendar.add_note(THURSDAY, text)
        self.assertEqual(self.texts(THURSDAY), [text])

    def test_notes_are_not_the_journal(self) -> None:
        self.calendar.add_note(THURSDAY, "Bring the forms")
        self.assertEqual(self.book.journal.entries_on(THURSDAY), [])
        self.book.journal.add(THURSDAY, "Walked to the market")
        day = self.calendar.on(THURSDAY)
        self.assertEqual(([n.text for n in day.notes], day.bullets), (["Bring the forms"], 1))

    def test_coming_up_is_the_next_two_weeks_with_something_on(self) -> None:
        last = THURSDAY + timedelta(days=UPCOMING_DAYS - 1)
        self.calendar.add_event(THURSDAY - timedelta(days=1), "Yesterday's")
        self.calendar.add_event(THURSDAY, "Dentist", "14:30")
        self.calendar.add_note(date(2026, 12, 12), "Book the vet")
        self.calendar.add_event(last, "The last day looked at")
        self.calendar.add_event(last + timedelta(days=1), "Too far ahead")
        upcoming = self.calendar.upcoming()
        self.assertEqual([day.day for day in upcoming], [THURSDAY, date(2026, 12, 12), last])
        self.assertEqual(upcoming[1].notes[0].text, "Book the vet")
        self.today = last + timedelta(days=1)
        self.assertEqual([d.events[0].title for d in self.calendar.upcoming()], ["Too far ahead"])

    def test_nothing_coming_up(self) -> None:
        self.calendar.add_event(THURSDAY - timedelta(days=1), "Yesterday's")
        self.assertEqual(self.calendar.upcoming(), [])


class DayNoteSyncTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        folder = Path(self._dir.name)
        books = []
        for name in ("computer", "phone"):
            database = Database(folder / f"{name}.db")
            self.addCleanup(database.close)
            books.append(Book(database, clock=lambda: THURSDAY))
        self.computer, self.phone = books

    def sync(self) -> None:
        self.phone.merge(self.computer.changes_since())
        self.computer.merge(self.phone.changes_since())

    def test_notes_travel_both_ways_with_their_changes_and_deletes(self) -> None:
        self.assertGreaterEqual(PROTOCOL_VERSION, 5, "day notes need the newer protocol")
        first = self.computer.calendar.add_note(THURSDAY, "Book the vet")
        self.computer.calendar.add_note(THURSDAY, "Bring the forms")
        self.sync()
        copies = self.phone.calendar.on(THURSDAY).notes
        self.assertEqual([n.text for n in copies], ["Book the vet", "Bring the forms"])
        self.phone.calendar.change_note(copies[0].id, "Book the vet for Tuesday")
        self.sync()
        self.assertEqual(self.computer.calendar.on(THURSDAY).notes[0].text,
                         "Book the vet for Tuesday")  # fmt: skip
        self.computer.calendar.delete_note(first.id)
        self.sync()
        self.assertEqual([n.text for n in self.phone.calendar.on(THURSDAY).notes],
                         ["Bring the forms"])  # fmt: skip

    def note(self, **data: object) -> Change:
        good: dict[str, object] = {
            "day": "2026-12-10", "position": 1.0, "text": "Book the vet",
            "created_at": "2026-12-10T08:00:00", "updated_at": "2026-12-10T08:00:00",
        }  # fmt: skip
        good.update(data)
        return Change("day_note", "d" * 32, "1800000000000-0000-00000000000000ff", good)

    def test_hostile_notes_are_refused_and_the_rest_merge(self) -> None:
        hostile = [
            self.note(day="2026-13-40"), self.note(day="'; DROP TABLE day_notes; --"),
            self.note(day=None), self.note(position="first"), self.note(position=None),
            self.note(text=""), self.note(text="   "), self.note(text="x" * 201),
            self.note(text=["Book the vet"]), self.note(text={"nested": "dict"}),
            self.note(created_at=None),
        ]  # fmt: skip
        for change in hostile:
            result = self.phone.merge([change])
            self.assertEqual((result.applied, result.rejected), (0, 1), change.data)
        sql = self.note(text="Robert'); DROP TABLE day_notes; --")
        self.assertEqual(self.phone.merge([sql]).applied, 1)
        self.assertEqual(self.phone.calendar.on(THURSDAY).notes[0].text, sql.data["text"])


class SchemaElevenTests(unittest.TestCase):
    """A profile saved before day notes (schema 11) opens, keeps everything, and gains them."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.path = Path(self._dir.name) / "book.db"
        connection = sqlite3.connect(self.path)
        connection.executescript(FIXTURE.read_text(encoding="utf-8"))
        connection.execute("PRAGMA user_version = 11")
        connection.commit()
        connection.close()

    def open(self) -> Book:
        database = Database(self.path)
        self.addCleanup(database.close)
        return Book(database, clock=lambda: date(2026, 12, 3))

    def test_it_opens_with_everything_kept(self) -> None:
        book = self.open()
        connection = sqlite3.connect(self.path)
        self.addCleanup(connection.close)
        self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], SCHEMA_VERSION)
        day = book.calendar.on(date(2026, 12, 3))
        self.assertEqual([event.title for event in day.events], ["Market day"])
        self.assertEqual((day.notes, day.done, day.bullets), ((), ("Water the ferns",), 1))
        guild = book.calendar.on(date(2026, 12, 4)).events
        self.assertEqual([(e.time, e.title) for e in guild], [("19:00", "Guild meeting")])
        month = book.budget.month(date(2026, 12, 3))
        self.assertEqual(month.actual(Flow.INCOME), 160000)

    def test_it_gains_day_notes_that_sync(self) -> None:
        book = self.open()
        before = {change.uid for change in book.changes_since()}
        book.calendar.add_note(date(2026, 12, 3), "Bring the forms")
        new = [change for change in book.changes_since() if change.uid not in before]
        self.assertEqual([change.kind for change in new], ["day_note"])
        self.assertEqual(new[0].data["text"], "Bring the forms")


if __name__ == "__main__":
    unittest.main()
