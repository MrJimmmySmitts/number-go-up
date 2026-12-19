"""Tests for journal bullets at levels: matching edits, the tier, moving, deleting, storing."""

from __future__ import annotations

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing

from numbergoup.domain.constants import DATABASE_NAME, MAX_BULLET_LENGTH
from numbergoup.domain.errors import UserError
from numbergoup.domain.notes import clean_note
from numbergoup.domain.outline import branch_end
from numbergoup.domain.outline_matching import Matching, match_lines
from numbergoup.service.book import Book
from numbergoup.storage.database import Database

DAY = date(2026, 12, 19)
OTHER = date(2026, 12, 18)
FIXTURES = Path(__file__).resolve().parent / "fixtures"


class MatchingTests(unittest.TestCase):
    """Lines as typed keep the bullets they continue."""

    def test_nothing_changed(self) -> None:
        self.assertEqual(match_lines(["a", "b"], ["a", "b"]), Matching((0, 1), ()))

    def test_a_line_added_between(self) -> None:
        self.assertEqual(match_lines(["a", "b"], ["a", "new", "b"]), Matching((0, None, 1), ()))

    def test_a_line_changed_keeps_its_bullet(self) -> None:
        self.assertEqual(match_lines(["a", "b", "c"], ["a", "B!", "c"]), Matching((0, 1, 2), ()))

    def test_a_line_deleted(self) -> None:
        self.assertEqual(match_lines(["a", "b", "c"], ["a", "c"]), Matching((0, 2), (1,)))

    def test_a_split_keeps_the_first_half(self) -> None:
        matching = match_lines(["Coffeewalk", "x"], ["Coffee", "walk", "x"])
        self.assertEqual(matching, Matching((0, None, 1), ()))

    def test_two_lines_joined_keep_the_first(self) -> None:
        self.assertEqual(match_lines(["Coffee", "walk"], ["Coffeewalk"]), Matching((0,), (1,)))

    def test_everything_replaced_and_empty(self) -> None:
        self.assertEqual(match_lines(["a"], ["x", "y"]), Matching((0, None), ()))
        self.assertEqual(match_lines(["a", "b"], []), Matching((), (0, 1)))
        self.assertEqual(match_lines([], ["a"]), Matching((None,), ()))

    def test_repeated_lines(self) -> None:
        self.assertEqual(match_lines(["x", "x"], ["x", "x", "x"]), Matching((0, 1, None), ()))

    def test_a_branch_ends_at_the_next_bullet_as_high(self) -> None:
        levels = [0, 1, 2, 1, 0, 1]
        self.assertEqual(branch_end(levels, 0), 4)
        self.assertEqual(branch_end(levels, 1), 3)
        self.assertEqual(branch_end(levels, 2), 3)
        self.assertEqual(branch_end(levels, 4), 6)


class BulletLengthTests(unittest.TestCase):
    """A bullet can be 10,000 characters long, in the journal and in notes."""

    def test_the_limit(self) -> None:
        self.assertEqual(MAX_BULLET_LENGTH, 10_000)
        with tempfile.TemporaryDirectory() as folder:
            book = Book(Database(Path(folder) / DATABASE_NAME))
            try:
                long = "word " * 1999 + "words"  # 10,000 characters
                self.assertEqual(len(long), 10_000)
                self.assertEqual(book.journal.add(DAY, long).text, long)
                self.assertEqual(clean_note("", [long])[1], (long,))
                for refused in (
                    lambda: book.journal.add(DAY, long + "!"),
                    lambda: clean_note("", [long + "!"]),
                ):
                    with self.subTest(), self.assertRaises(UserError):
                        refused()
            finally:
                book.close()


class JournalLevelTests(unittest.TestCase):
    """The journal service keeps levels, counts top bullets and moves branches."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.database = Database(Path(self._dir.name) / DATABASE_NAME)
        self.book = Book(self.database)
        self.addCleanup(self.book.close)
        self.journal = self.book.journal

    def write(self, *bullets: tuple[int, str], day: date = DAY) -> list[int]:
        ids: list[int] = []
        for level, text in bullets:
            ids.append(self.journal.add(day, text, ids[-1] if ids else None, level).id)
        return ids

    def shown(self, day: date = DAY) -> list[tuple[int, str]]:
        return [(entry.level, entry.text) for entry in self.journal.entries_on(day)]

    def test_only_top_bullets_count_towards_the_tier(self) -> None:
        self.write((0, "a"), (1, "b"), (1, "c"), (0, "d"))
        state = self.journal.state(DAY)
        self.assertEqual(state.bullets, 2)
        self.assertEqual(state.next_tier[0] if state.next_tier else None, 3, "3 for the next")
        self.assertEqual(self.journal.days(), {DAY})
        self.assertEqual(self.book.progress.records().best_journal, 2)

    def test_a_level_change_rescores_the_day(self) -> None:
        ids = self.write((0, "a"), (0, "b"), (0, "c"))
        self.assertEqual(self.journal.state(DAY).bullets, 3)
        self.journal.update(ids[2], "c", 1)
        self.assertEqual(self.journal.state(DAY).bullets, 2)
        self.assertEqual(self.shown(), [(0, "a"), (0, "b"), (1, "c")])
        self.journal.update(ids[2], "c again")  # no level given: it keeps its own
        self.assertEqual(self.shown()[2], (1, "c again"))

    def test_levels_are_kept_within_bounds(self) -> None:
        ids = self.write((0, "a"), (9, "b"), (-3, "c"))
        self.assertEqual(self.shown(), [(0, "a"), (1, "b"), (0, "c")])
        self.journal.update(ids[0], "a", 2)  # the first bullet is always shown at the top
        self.assertEqual(self.shown(), [(0, "a"), (1, "b"), (0, "c")])
        self.assertEqual(self.journal.state(DAY).bullets, 2, "a day with bullets counts one")

    def test_moving_a_bullet_takes_its_branch_to_the_top_there(self) -> None:
        ids = self.write((0, "walk"), (1, "long way"), (2, "river"), (1, "home"), (0, "read"))
        self.write((0, "slept"), day=OTHER)
        self.journal.move(ids[1], OTHER)
        self.assertEqual(self.shown(), [(0, "walk"), (1, "home"), (0, "read")])
        self.assertEqual(self.shown(OTHER), [(0, "slept"), (0, "long way"), (1, "river")])
        self.assertEqual(self.journal.state(OTHER).bullets, 2)

    def test_deleting_a_branch_or_one_bullet(self) -> None:
        ids = self.write((0, "walk"), (1, "long way"), (2, "river"), (0, "read"), (1, "a book"))
        self.journal.delete(ids[3])  # just the bullet: the one under it moves up
        self.assertEqual(self.shown(), [(0, "walk"), (1, "long way"), (2, "river"), (1, "a book")])
        self.journal.delete_branch(ids[1])
        self.assertEqual(self.shown(), [(0, "walk"), (1, "a book")])
        self.assertEqual([e.text for e in self.journal.branch(ids[0])], ["walk", "a book"])

    def test_the_level_is_stored_in_its_own_column(self) -> None:
        ids = self.write((0, "a"), (1, "b"))
        rows = self.database.connection.execute(
            "SELECT text, level FROM journal_entries WHERE id IN (?, ?) ORDER BY id", ids
        ).fetchall()
        self.assertEqual([tuple(row) for row in rows], [("a", 0), ("b", 1)])
        with self.assertRaises(sqlite3.IntegrityError), self.database.transaction() as connection:
            connection.execute("UPDATE journal_entries SET level = 4 WHERE id = ?", (ids[1],))


class OlderJournalTests(unittest.TestCase):
    """A profile from before levels opens with its bullets at the top."""

    def test_schema_21_bullets_open_at_the_top(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / DATABASE_NAME
            raw = sqlite3.connect(path)
            raw.executescript((FIXTURES / "schema_v21.sql").read_text(encoding="utf-8"))
            uids = iter(f"uid-{n}" for n in range(10))
            raw.create_function("ngu_uid", 0, lambda: next(uids))  # as the old app's triggers
            raw.create_function("ngu_stamp", 0, lambda: "1797582373198-0000-b61d66bc8b495dd4")
            for position, text in enumerate(("walk", "long way"), start=1):
                raw.execute(
                    "INSERT INTO journal_entries"
                    " (entry_date, position, text, created_at, updated_at)"
                    " VALUES (?, ?, ?, '2026-12-18T09:00:00', '2026-12-18T09:00:00')",
                    (DAY.isoformat(), float(position), text),
                )
            raw.commit()
            raw.close()
            book = Book(Database(path))
            try:
                entries = book.journal.entries_on(DAY)
                shown = [(entry.level, entry.text) for entry in entries]
                self.assertEqual(shown, [(0, "walk"), (0, "long way")])
                self.assertEqual(book.journal.state(DAY).bullets, 2)
            finally:
                book.close()


if __name__ == "__main__":
    unittest.main()
