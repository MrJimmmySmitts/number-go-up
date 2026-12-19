"""Tests for edge cases in the core: old Daybook data, schedules, notes and the journal task."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.domain.constants import DATABASE_NAME, MAX_LEGACY_IMPORT_BYTES
from numbergoup.domain.errors import UserError
from numbergoup.domain.notes import MAX_NOTE_BULLETS, MAX_TITLE_LENGTH, clean_note
from numbergoup.domain.schedule import describe_schedule
from numbergoup.service.book import Book
from numbergoup.storage import legacy
from numbergoup.storage.database import Database
from numbergoup.storage.legacy import import_legacy_json, legacy_database_paths
from numbergoup.storage.tasks import TaskStore

TODAY = date(2026, 12, 3)


class FolderTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.folder = Path(self._dir.name)


class LegacyJsonTests(FolderTests):
    def setUp(self) -> None:
        super().setUp()
        self.database = Database(self.folder / DATABASE_NAME)
        self.addCleanup(self.database.close)
        self.json = self.folder / "daybook.json"

    def bullets(self) -> list[str]:
        rows = self.database.connection.execute("SELECT text FROM journal_entries ORDER BY id")
        return [row[0] for row in rows]

    def titles(self) -> set[str]:
        rows = self.database.connection.execute("SELECT title FROM tasks WHERE kind != 'journal'")
        return {row[0] for row in rows}

    def test_damaged_missing_or_huge_files_are_skipped(self) -> None:
        before = (self.bullets(), self.titles())
        import_legacy_json(self.database, self.json)  # missing
        self.json.write_text("{not json", encoding="utf-8")
        import_legacy_json(self.database, self.json)
        self.json.write_text(json.dumps({"entries": [{"day": "2026-12-01", "text": "x"}]}))
        with mock.patch.object(legacy, "MAX_LEGACY_IMPORT_BYTES", 10):
            import_legacy_json(self.database, self.json)
        self.assertLess(10, MAX_LEGACY_IMPORT_BYTES)
        self.assertEqual((self.bullets(), self.titles()), before)

    def test_empty_migrated_and_done_items_are_left_behind(self) -> None:
        self.json.write_text(
            json.dumps(
                {
                    "entries": [
                        {"day": "2026-12-01", "text": "   "},
                        {"day": "2026-12-01", "text": "moved", "status": "migrated"},
                        {"day": "not a day", "text": "lost"},
                        {"day": "2026-12-01", "text": "  kept   bullet "},
                    ],
                    "tasks": [
                        {"title": "Finished", "status": "done"},
                        {"status": "open"},
                        "not a task",
                        {"title": "Still to do", "priority": "high", "status": "open"},
                    ],
                }
            ),
            encoding="utf-8",
        )
        import_legacy_json(self.database, self.json)
        self.assertEqual(self.bullets(), ["kept bullet"])
        self.assertIn("Still to do", self.titles())
        self.assertNotIn("Finished", self.titles())

    def test_the_old_data_folder_and_its_override(self) -> None:
        with mock.patch.dict(os.environ, {"DAYBOOK_DATA_DIR": str(self.folder)}):
            paths = legacy_database_paths()
        self.assertEqual(paths[0], self.folder / "daybook.db")
        self.assertEqual(len(paths), 2, "then the usual folder")
        with mock.patch.dict(os.environ, {"DAYBOOK_DATA_DIR": ""}):
            self.assertEqual(len(legacy_database_paths()), 1)


class ScheduleTests(unittest.TestCase):
    def test_descriptions(self) -> None:
        self.assertEqual(describe_schedule(0), "Not scheduled")
        self.assertEqual(describe_schedule(0b1111111), "Every day")
        self.assertEqual(describe_schedule(0b0001000), "Thu")


class NoteTests(unittest.TestCase):
    def test_limits(self) -> None:
        with self.assertRaisesRegex(UserError, "title"):
            clean_note("x" * (MAX_TITLE_LENGTH + 1), ["a"])
        with self.assertRaisesRegex(UserError, "bullets"):
            clean_note("", ["a"] * (MAX_NOTE_BULLETS + 1))
        with self.assertRaisesRegex(UserError, "Write something"):
            clean_note("  ", ["", "  "])
        self.assertEqual(
            clean_note("  A   list ", ["milk", "", " eggs "]), ("A list", ("milk", "eggs"), (0, 0))
        )


class JournalTaskTests(FolderTests):
    def test_the_journal_task_comes_back_if_it_goes_missing(self) -> None:
        database = Database(self.folder / DATABASE_NAME)
        book = Book(database, clock=lambda: TODAY)
        self.addCleanup(book.close)
        store = TaskStore(database)
        first = store.journal_task()
        with database.transaction() as connection:
            connection.execute("DELETE FROM tasks WHERE kind = 'journal'")
        again = store.journal_task()
        self.assertNotEqual(again.id, first.id)
        self.assertEqual(again.title, first.title)


if __name__ == "__main__":
    unittest.main()
