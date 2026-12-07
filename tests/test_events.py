"""Tests for the calendar: events, the month, what's on each day, and events syncing.

Also that a profile from before events (schema 9) still opens.
"""

from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.domain.calendar import CalendarDay, month_dates, month_start, shift_month
from numbergoup.domain.errors import UserError
from numbergoup.domain.events import clean_event, clean_time
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.service.book import Book
from numbergoup.service.hub import TOPIC_EVENTS
from numbergoup.storage.database import Database
from numbergoup.storage.schema import SCHEMA_VERSION
from numbergoup.sync.changes import Change
from numbergoup.sync.handshake import PROTOCOL_VERSION

MONDAY = date(2026, 12, 7)
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "schema_v9.sql"
STAT = next(iter(Skill))


class TimeTests(unittest.TestCase):
    def test_times_as_people_type_them(self) -> None:
        for typed, stored in (
            ("", ""), ("  ", ""), ("9", "09:00"), ("9:30", "09:30"), ("09.30", "09:30"),
            ("21:00", "21:00"), ("0:05", "00:05"), ("7pm", "19:00"), ("7:15 am", "07:15"),
            ("12am", "00:00"), ("12pm", "12:00"), ("12:30PM", "12:30"),
        ):  # fmt: skip
            self.assertEqual(clean_time(typed), stored, typed)

    def test_anything_else_is_refused(self) -> None:
        for typed in ("24:00", "9:60", "13pm", "0am", "noon", "9:3", "930", "9:30:00",
                      "'; DROP TABLE events; --", "1" * 500):  # fmt: skip
            with self.assertRaisesRegex(UserError, "Write the time", msg=typed):
                clean_time(typed)

    def test_titles_are_tidied_and_checked(self) -> None:
        self.assertEqual(clean_event("  Guild   meeting ", "7pm"), ("Guild meeting", "19:00"))
        with self.assertRaisesRegex(UserError, "can't be empty"):
            clean_event("   ", "")
        with self.assertRaisesRegex(UserError, "too long"):
            clean_event("x" * 201, "")


class MonthTests(unittest.TestCase):
    def test_a_month_is_six_weeks_from_a_monday(self) -> None:
        dates = month_dates(date(2026, 12, 17))
        self.assertEqual(len(dates), 42)
        self.assertEqual(dates[0], date(2026, 11, 30), "the Monday before the 1st")
        self.assertTrue(all(day.weekday() == index % 7 for index, day in enumerate(dates)))
        self.assertIn(date(2026, 12, 31), dates)
        self.assertEqual(month_dates(date(2026, 6, 9))[0], date(2026, 6, 1), "a Monday 1st")

    def test_turning_the_months(self) -> None:
        self.assertEqual(month_start(date(2026, 12, 17)), date(2026, 12, 1))
        self.assertEqual(shift_month(date(2026, 12, 1), 1), date(2027, 1, 1))
        self.assertEqual(shift_month(date(2026, 1, 1), -1), date(2025, 12, 1))
        self.assertEqual(shift_month(date(2026, 3, 1), -14), date(2025, 1, 1))

    def test_an_empty_day(self) -> None:
        self.assertTrue(CalendarDay(MONDAY).empty)
        self.assertFalse(CalendarDay(MONDAY, bullets=1).empty)


class CalendarServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.today = MONDAY
        self.database = Database(Path(self._dir.name) / "book.db")
        self.addCleanup(self.database.close)
        self.book = Book(self.database, clock=lambda: self.today)
        self.heard: list[str] = []
        self.book.subscribe(self.heard.append)

    def test_events_in_order_all_day_first(self) -> None:
        calendar = self.book.calendar
        calendar.add_event(MONDAY, "Dentist", "2:30pm")
        calendar.add_event(MONDAY, "Breakfast with Sam", "8")
        calendar.add_event(MONDAY, "Market day")
        events = calendar.on(MONDAY).events
        self.assertEqual([(e.time, e.title) for e in events],
                         [("", "Market day"), ("08:00", "Breakfast with Sam"),
                          ("14:30", "Dentist")])  # fmt: skip
        self.assertIn(TOPIC_EVENTS, self.heard)

    def test_changing_and_deleting_an_event(self) -> None:
        calendar = self.book.calendar
        event = calendar.add_event(MONDAY, "Dentist", "14:30")
        moved = calendar.change_event(event.id, date(2026, 12, 9), "Dentist (moved)", "")
        self.assertEqual(
            (moved.day, moved.time, moved.title), (date(2026, 12, 9), "", "Dentist (moved)")
        )
        self.assertEqual(calendar.on(MONDAY).events, ())
        self.assertEqual(calendar.delete_event(event.id).title, "Dentist (moved)")
        self.assertEqual(calendar.on(date(2026, 12, 9)).events, ())
        for attempt in (
            lambda: calendar.delete_event(event.id),
            lambda: calendar.change_event(event.id, MONDAY, "Again", ""),
        ):
            with self.assertRaisesRegex(UserError, "no longer exists"):
                attempt()

    def test_a_bad_event_changes_nothing(self) -> None:
        calendar = self.book.calendar
        event = calendar.add_event(MONDAY, "Dentist", "14:30")
        with self.assertRaises(UserError):
            calendar.add_event(MONDAY, "Lunch", "25:00")
        with self.assertRaises(UserError):
            calendar.change_event(event.id, MONDAY, "", "")
        self.assertEqual([e.title for e in calendar.on(MONDAY).events], ["Dentist"])

    def test_sql_in_an_event_is_only_text(self) -> None:
        title = "Robert'); DROP TABLE events; --"
        self.book.calendar.add_event(MONDAY, title)
        self.assertEqual(self.book.calendar.on(MONDAY).events[0].title, title)

    def test_duties_are_due_from_today_and_done_tasks_show_on_their_day(self) -> None:
        bins = self.book.tasks.add("Put the bins out", Rarity.COMMON, [STAT], weekdays=0b0001001)
        walk = self.book.tasks.add("Go for a walk", Rarity.COMMON, [STAT])  # daily: never "due"
        self.book.tasks.log(walk.id)
        monday, tuesday, thursday = (self.book.calendar.on(date(2026, 12, d)) for d in (7, 8, 10))
        self.assertEqual(monday.due, ("Put the bins out",))
        self.assertEqual(monday.done, ("Go for a walk",))
        self.assertEqual(tuesday.due, ())
        self.assertEqual(thursday.due, ("Put the bins out",))
        self.book.tasks.log(bins.id)
        monday = self.book.calendar.on(MONDAY)
        self.assertEqual(monday.due, (), "done, so no longer due")
        self.assertEqual(set(monday.done), {"Go for a walk", "Put the bins out"})
        self.today = date(2026, 12, 11)
        self.assertEqual(self.book.calendar.on(date(2026, 12, 10)).due, (), "a past day")

    def test_the_journal_shows_its_bullets_but_not_as_a_task(self) -> None:
        self.book.journal.add(MONDAY, "Walked to the market")
        self.book.journal.add(MONDAY, "Fed the chooks")
        day = self.book.calendar.on(MONDAY)
        self.assertEqual(day.bullets, 2)
        self.assertEqual(day.done, (), "the journal scores itself, unseen here")

    def test_a_month_of_days(self) -> None:
        self.book.calendar.add_event(date(2027, 1, 2), "New year party")
        days = self.book.calendar.month(date(2026, 12, 1))
        self.assertEqual([d.day for d in days], month_dates(date(2026, 12, 1)))
        self.assertEqual(next(d for d in days if d.day == date(2027, 1, 2)).events[0].title,
                         "New year party", "the days after the month show theirs too")  # fmt: skip
        self.assertEqual(self.book.calendar.days(MONDAY, date(2026, 12, 1)), [])


class EventSyncTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        folder = Path(self._dir.name)
        self.books = []
        for name in ("computer", "phone"):
            database = Database(folder / f"{name}.db")
            self.addCleanup(database.close)
            self.books.append(Book(database, clock=lambda: MONDAY))
        self.computer, self.phone = self.books

    def sync(self) -> None:
        self.phone.merge(self.computer.changes_since())
        self.computer.merge(self.phone.changes_since())

    def test_events_travel_both_ways_with_their_changes_and_deletes(self) -> None:
        self.assertGreaterEqual(PROTOCOL_VERSION, 3, "events need the newer protocol")
        dentist = self.computer.calendar.add_event(MONDAY, "Dentist", "14:30")
        self.sync()
        (copy,) = self.phone.calendar.on(MONDAY).events
        self.assertEqual((copy.time, copy.title), ("14:30", "Dentist"))
        self.phone.calendar.change_event(copy.id, MONDAY, "Dentist", "15:00")
        self.sync()
        self.assertEqual(self.computer.calendar.on(MONDAY).events[0].time, "15:00")
        self.computer.calendar.delete_event(dentist.id)
        self.sync()
        self.assertEqual(self.phone.calendar.on(MONDAY).events, ())

    def event(self, **data: object) -> Change:
        good: dict[str, object] = {
            "day": "2026-12-07", "time": "09:00", "title": "Dentist",
            "created_at": "2026-12-07T08:00:00", "updated_at": "2026-12-07T08:00:00",
        }  # fmt: skip
        good.update(data)
        return Change("event", "e" * 32, "1800000000000-0000-00000000000000ff", good)

    def test_hostile_events_are_refused_and_the_rest_merge(self) -> None:
        hostile = [
            self.event(day="2026-13-40"), self.event(day="'; DROP TABLE events; --"),
            self.event(day=None), self.event(time="25:00"), self.event(time="9am"),
            self.event(title=""), self.event(title="   "), self.event(title="x" * 201),
            self.event(title=["Dentist"]), self.event(title={"nested": "dict"}),
            self.event(created_at=None),
        ]  # fmt: skip
        for change in hostile:
            result = self.phone.merge([change])
            self.assertEqual((result.applied, result.rejected), (0, 1), change.data)
        sql = self.event(title="Robert'); DROP TABLE events; --")
        self.assertEqual(self.phone.merge([sql]).applied, 1)
        self.assertEqual(self.phone.calendar.on(MONDAY).events[0].title, sql.data["title"])

    def test_a_change_of_an_unknown_kind_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            Change.from_dict({"kind": "events", "uid": "x", "stamp": "1", "data": {}})


class SchemaNineTests(unittest.TestCase):
    """A profile saved before events (schema 9) opens, keeps everything, and gains them."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.path = Path(self._dir.name) / "book.db"
        connection = sqlite3.connect(self.path)
        connection.executescript(FIXTURE.read_text(encoding="utf-8"))
        connection.execute("PRAGMA user_version = 9")
        connection.commit()
        connection.close()

    def test_it_opens_with_everything_kept(self) -> None:
        database = Database(self.path)
        self.addCleanup(database.close)
        connection = database.connection
        self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], SCHEMA_VERSION)
        book = Book(database, clock=lambda: date(2026, 12, 3))
        titles = {state.task.title for state in book.tasks.states()}
        self.assertIn("Water the ferns", titles)
        self.assertEqual([n.title for n in book.notes.all()], ["Shopping"])
        self.assertEqual([e.text for e in book.journal.entries_on(date(2026, 12, 3))],
                         ["Walked to the market"])  # fmt: skip
        day = book.calendar.on(date(2026, 12, 3))
        self.assertEqual(day.done, ("Water the ferns",))
        self.assertEqual(day.bullets, 1)
        ledger = connection.execute("SELECT game, action FROM ledger").fetchall()
        self.assertEqual([tuple(row) for row in ledger], [("arcade", "score")])

    def test_it_gains_events_that_sync(self) -> None:
        database = Database(self.path)
        self.addCleanup(database.close)
        book = Book(database, clock=lambda: date(2026, 12, 3))
        before = {change.uid for change in book.changes_since()}
        event = book.calendar.add_event(date(2026, 12, 4), "Guild meeting", "19:00")
        new = [change for change in book.changes_since() if change.uid not in before]
        self.assertEqual([change.kind for change in new], ["event"])
        self.assertEqual(new[0].data["title"], event.title)


if __name__ == "__main__":
    unittest.main()
