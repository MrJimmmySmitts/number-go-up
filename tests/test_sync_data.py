"""Tests for sync-ready data: the change clock, uids, stamps and tombstones (schema v7)."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from checks import add_default_tasks

from numbergoup.catalogue import JOURNAL_TASK_UID, catalogue_uid
from numbergoup.domain.clock import MAX_COUNTER, HybridClock, Stamp, new_device_id
from numbergoup.domain.constants import DATABASE_NAME
from numbergoup.domain.notes import NoteColour
from numbergoup.domain.settings import CHARACTER_NAME, is_shared
from numbergoup.service.book import Book
from numbergoup.storage.database import Database

TODAY = date(2026, 12, 2)
DEVICE = "0123456789abcdef"


class Ticks:
    """A settable wall clock, in milliseconds."""

    def __init__(self, millis: int) -> None:
        self.millis = millis

    def __call__(self) -> int:
        return self.millis


class ClockTests(unittest.TestCase):
    def test_stamps_always_increase_and_sort_as_text(self) -> None:
        ticks = Ticks(1_000)
        clock = HybridClock(DEVICE, now=ticks)
        stamps = [clock.next(), clock.next()]  # same millisecond: the counter moves
        ticks.millis = 2_000
        stamps.append(clock.next())
        ticks.millis = 500  # the wall clock went back
        stamps.append(clock.next())
        self.assertEqual(stamps, sorted(stamps))
        self.assertEqual(len(set(stamps)), 4)
        self.assertEqual(Stamp.parse(stamps[1]), Stamp(1_000, 1, DEVICE))
        self.assertEqual(Stamp.parse(stamps[3]), Stamp(2_000, 1, DEVICE))

    def test_observing_another_device_moves_past_it(self) -> None:
        clock = HybridClock(DEVICE, now=Ticks(1_000))
        other = Stamp(9_000, 7, "f" * 16).text
        clock.observe(other)
        self.assertGreater(clock.next(), other)
        clock.observe("not a stamp")  # ignored
        clock.observe(Stamp(10, 0, DEVICE).text)  # older: ignored
        self.assertEqual(Stamp.parse(clock.next()).millis, 9_000)

    def test_a_stored_stamp_reads_as_these_numbers(self) -> None:
        # Pinned by value: profiles and other devices hold stamps in this form, and the
        # clock must move past the one it read, or a later edit could lose to an older one.
        text = "0000000009000-00ff-" + "f" * 16
        self.assertEqual(Stamp.parse(text), Stamp(9_000, 255, "f" * 16))
        self.assertEqual(Stamp(9_000, 255, "f" * 16).text, text)
        clock = HybridClock(DEVICE, now=Ticks(1_000))
        clock.observe(text)
        self.assertEqual(clock.next(), "0000000009000-0100-" + DEVICE)

    def test_counter_overflow_borrows_the_next_millisecond(self) -> None:
        clock = HybridClock(DEVICE, now=Ticks(1_000))
        clock.observe(Stamp(1_000, MAX_COUNTER, DEVICE).text)
        self.assertEqual(Stamp.parse(clock.next()), Stamp(1_001, 0, DEVICE))

    def test_bad_ids_and_stamps_are_refused(self) -> None:
        with self.assertRaises(ValueError):
            HybridClock("short")
        for text in ("", "1-2-3", f"{'1' * 13}-0000-{'z' * 16}", f"{'1' * 12}-0000-{DEVICE}"):
            with self.assertRaises(ValueError, msg=text):
                Stamp.parse(text)
        self.assertEqual(len(new_device_id()), 16)


class SyncDataTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.path = Path(self._dir.name) / DATABASE_NAME
        self.open()

    def tearDown(self) -> None:
        self.book.close()
        self._dir.cleanup()

    def open(self) -> None:
        self.database = Database(self.path)
        self.book = Book(self.database, clock=lambda: TODAY)
        if not self.book.tasks.states():
            add_default_tasks(self.book)

    def reopen(self) -> None:
        self.book.close()
        self.open()

    def one(self, query: str, *args: object) -> tuple:
        row = self.database.connection.execute(query, args).fetchone()
        return tuple(row) if row is not None else ()

    def tombstone(self, uid: str) -> tuple:
        return self.one("SELECT kind, stamp FROM tombstones WHERE uid = ?", uid)

    def test_every_row_has_a_uid_and_a_stamp(self) -> None:
        rows = self.database.connection.execute("SELECT uid, stamp FROM tasks").fetchall()
        uids = [row[0] for row in rows]
        self.assertTrue(all(uids) and all(row[1] for row in rows))
        self.assertEqual(len(uids), len(set(uids)))
        for row in rows:
            Stamp.parse(row[1])

    def test_built_in_tasks_match_on_every_device(self) -> None:
        title = "Do the dishes"
        uid = self.one("SELECT uid FROM tasks WHERE title = ?", title)[0]
        self.assertEqual(uid, catalogue_uid(title))
        self.assertEqual(
            self.one("SELECT uid FROM tasks WHERE kind = 'journal'")[0], JOURNAL_TASK_UID
        )
        self.assertIsNone(catalogue_uid("Something nobody wrote"))
        with tempfile.TemporaryDirectory() as folder:
            other = Database(Path(folder) / DATABASE_NAME)
            try:
                add_default_tasks(Book(other))
                theirs = other.connection.execute(
                    "SELECT uid FROM tasks WHERE title = ?", (title,)
                ).fetchone()[0]
                self.assertEqual(theirs, uid)
                self.assertNotEqual(other.clock.device, self.database.clock.device)
            finally:
                other.close()

    def test_the_device_id_is_kept(self) -> None:
        device = self.database.clock.device
        self.reopen()
        self.assertEqual(self.database.clock.device, device)

    def test_journal_edits_restamp_and_deletes_leave_a_tombstone(self) -> None:
        entry = self.book.journal.add(TODAY, "first")
        uid, stamp = self.one("SELECT uid, stamp FROM journal_entries WHERE id = ?", entry.id)
        self.book.journal.update(entry.id, "changed")
        uid2, stamp2 = self.one("SELECT uid, stamp FROM journal_entries WHERE id = ?", entry.id)
        self.assertEqual(uid2, uid)
        self.assertGreater(stamp2, stamp)
        self.book.journal.delete(entry.id)
        kind, deleted = self.tombstone(uid)
        self.assertEqual(kind, "journal")
        self.assertGreater(deleted, stamp2)

    def test_logs_are_named_after_their_task_and_day(self) -> None:
        state = self.book.tasks.find("Do the dishes")[0]
        self.book.tasks.log(state.task.id)
        uid = f"{catalogue_uid('Do the dishes')}@{TODAY.isoformat()}"
        self.assertTrue(self.one("SELECT stamp FROM logs WHERE uid = ?", uid))
        self.book.tasks.undo_log(state.task.id)
        self.assertEqual(self.tombstone(uid)[0], "log")
        self.book.tasks.log(state.task.id)  # done again: the tombstone goes
        self.assertEqual(self.tombstone(uid), ())
        self.assertTrue(self.one("SELECT stamp FROM logs WHERE uid = ?", uid))

    def test_task_edits_restamp(self) -> None:
        task = self.book.tasks.find("Do the dishes")[0].task
        before = self.one("SELECT stamp FROM tasks WHERE id = ?", task.id)[0]
        self.book.tasks.rename(task.id, "Do the dishes properly")
        after = self.one("SELECT uid, stamp FROM tasks WHERE id = ?", task.id)
        self.assertEqual(after[0], catalogue_uid("Do the dishes"), "the uid never changes")
        self.assertGreater(after[1], before)

    def test_notes_and_settings_are_stamped(self) -> None:
        note = self.book.notes.save(None, "List", ["eggs"], NoteColour.GREEN)
        uid = self.one("SELECT uid FROM notes WHERE id = ?", note.id)[0]
        self.book.notes.delete(note.id)
        self.assertEqual(self.tombstone(uid)[0], "note")
        self.book.set_setting(CHARACTER_NAME, "Allo")
        first = self.one("SELECT stamp FROM settings WHERE key = ?", CHARACTER_NAME)[0]
        self.book.set_setting(CHARACTER_NAME, "Allo Bear")
        self.assertGreater(
            self.one("SELECT stamp FROM settings WHERE key = ?", CHARACTER_NAME)[0], first
        )

    def test_stamps_keep_increasing_after_the_clock_goes_back(self) -> None:
        entry = self.book.journal.add(TODAY, "now")
        before = self.one("SELECT stamp FROM journal_entries WHERE id = ?", entry.id)[0]
        self.book.close()
        with mock.patch("numbergoup.domain.clock.wall_millis", return_value=1):
            self.open()
            self.book.journal.update(entry.id, "after the clock went back")
        after = self.one("SELECT stamp FROM journal_entries WHERE id = ?", entry.id)[0]
        self.assertGreater(after, before)

    def test_rows_written_with_their_own_stamp_keep_it(self) -> None:
        """What merging from another device relies on: given uids and stamps are kept."""
        stamp = Stamp(1_234, 0, "f" * 16).text
        with self.database.transaction() as connection:
            connection.execute(
                "INSERT INTO journal_entries (uid, stamp, entry_date, position, text,"
                " created_at, updated_at) VALUES ('abc', ?, ?, 1, 'from the phone', '', '')",
                (stamp, TODAY.isoformat()),
            )
        self.assertEqual(self.one("SELECT stamp FROM journal_entries WHERE uid = 'abc'"), (stamp,))
        newer = Stamp(5_678, 0, "f" * 16).text
        with self.database.transaction() as connection:
            connection.execute(
                "UPDATE journal_entries SET text = 'edited', stamp = ? WHERE uid = 'abc'", (newer,)
            )
        self.assertEqual(self.one("SELECT stamp FROM journal_entries WHERE uid = 'abc'"), (newer,))

    def test_only_profile_settings_are_shared(self) -> None:
        self.assertTrue(is_shared(CHARACTER_NAME))
        for key in ("theme", "sound", "sound.volume", "window", "mini.size", "daily.filters"):
            self.assertFalse(is_shared(key), key)


if __name__ == "__main__":
    unittest.main()
