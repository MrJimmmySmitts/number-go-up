"""Tests for a note's bullet levels: how they're kept, stored, read back and copied as text."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.domain.constants import DATABASE_NAME
from numbergoup.domain.errors import UserError
from numbergoup.domain.notes import (
    NoteColour,
    clean_note,
    read_bullet,
    stored_bullet,
)
from numbergoup.domain.outline import bullet_line, tidy_levels
from numbergoup.domain.outline_text import as_markdown, read_outline
from numbergoup.service.book import Book
from numbergoup.storage.database import Database


class LevelRuleTests(unittest.TestCase):
    """The rules existing notes depend on, pinned by their values."""

    def test_levels_are_tidied(self) -> None:
        self.assertEqual(tidy_levels([]), ())
        self.assertEqual(tidy_levels([2, 1, 3, 3, 0]), (0, 1, 2, 3, 0), "one deeper at most")
        self.assertEqual(tidy_levels([0, 1, 2, 3, 4, 9]), (0, 1, 2, 3, 3, 3), "three under, most")
        self.assertEqual(tidy_levels([-4, 1, -1]), (0, 1, 0))

    def test_the_stored_form(self) -> None:
        self.assertEqual(stored_bullet(0, "milk"), "milk")
        self.assertEqual(stored_bullet(2, "oat"), "\t\toat")
        self.assertEqual(read_bullet("\t\toat"), (2, "oat"))
        self.assertEqual(read_bullet("milk"), (0, "milk"), "a bullet from before levels")
        self.assertEqual(read_bullet("\t" * 10_000 + "x"), (3, "x"), "too deep is cut")
        self.assertEqual(read_bullet("a\tb"), (0, "a\tb"), "only leading tabs count")

    def test_cleaning_keeps_each_bullets_level(self) -> None:
        self.assertEqual(
            clean_note("List", ["Fruit", " apples ", "", "pears"], [0, 1, 3, 1]),
            ("List", ("Fruit", "apples", "pears"), (0, 1, 1)),
        )
        self.assertEqual(
            clean_note("", ["Fruit", "", "apples"], [0, 1, 2]),
            ("", ("Fruit", "apples"), (0, 1)),
            "a bullet under a dropped one moves up",
        )
        self.assertEqual(clean_note("", ["a", "b"]), ("", ("a", "b"), (0, 0)), "levels left out")
        self.assertEqual(
            clean_note("", ["a\t\tb"], [1]), ("", ("a b",), (0,)), "typed tabs never reach a store"
        )
        with self.assertRaises(UserError):
            clean_note("", ["", " "], [1, 2])

    def test_a_bullet_as_a_line(self) -> None:
        self.assertEqual(bullet_line(0, "milk"), "•  milk")
        self.assertEqual(bullet_line(1, "oat"), "   ◦  oat")
        self.assertEqual(bullet_line(3, "x", "-"), "---◦  x")


class OutlineTextTests(unittest.TestCase):
    def test_copied_as_a_markdown_list(self) -> None:
        self.assertEqual(
            as_markdown([(0, "Fruit"), (1, "apples"), (2, "green"), (0, "Bread")]),
            "- Fruit\n  - apples\n    - green\n- Bread",
        )

    def test_a_copied_list_reads_back_the_same(self) -> None:
        outline = [(0, "Fruit"), (1, "apples"), (2, "green"), (3, "small"), (0, "Bread")]
        self.assertEqual(read_outline(as_markdown(outline)), outline)

    def test_other_apps_lists(self) -> None:
        self.assertEqual(
            read_outline("• Fruit\n\to apples\n\t\t* green\n\n1. Bread\n    2) rye\n"),
            [(0, "Fruit"), (1, "o apples"), (2, "green"), (0, "Bread"), (1, "rye")],
        )
        self.assertEqual(
            read_outline("    deep first\nback out\n  - a bit in"),
            [(0, "deep first"), (0, "back out"), (1, "a bit in")],
        )
        self.assertEqual(
            read_outline("a\n        b\n    c\n d"),
            [(0, "a"), (1, "b"), (1, "c"), (1, "d")],
            "levels are by indent, not by how far",
        )
        self.assertEqual(read_outline(" \n\n"), [])
        self.assertEqual(read_outline("-"), [(0, "-")], "a marker alone is text")


class StoredLevelTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.database = Database(Path(self._dir.name) / DATABASE_NAME)
        self.book = Book(self.database)
        self.addCleanup(self.book.close)

    def body(self, note_id: int) -> str:
        row = self.database.connection.execute(
            "SELECT body FROM notes WHERE id = ?", (note_id,)
        ).fetchone()
        return str(row[0])

    def put_body(self, note_id: int, body: str) -> None:
        with self.database.transaction() as connection:
            connection.execute("UPDATE notes SET body = ? WHERE id = ?", (body, note_id))

    def test_levels_are_saved_as_leading_tabs_and_read_back(self) -> None:
        note = self.book.notes.save(
            None, "Packing", ["Tent", "pegs", "spare", "Food"], NoteColour.GREEN, [0, 1, 2, 0]
        )
        self.assertEqual(self.body(note.id), '["Tent", "\\tpegs", "\\t\\tspare", "Food"]')
        again = self.book.notes.all()[0]
        self.assertEqual(again.bullets, ("Tent", "pegs", "spare", "Food"), "text without tabs")
        self.assertEqual(again.outline(), ((0, "Tent"), (1, "pegs"), (2, "spare"), (0, "Food")))
        self.book.notes.save(note.id, "Packing", ["Tent", "pegs"], NoteColour.GREEN)
        self.assertEqual(self.book.notes.all()[0].levels, (0, 0), "levels left out are top")

    def test_a_note_from_before_levels_opens_at_the_top(self) -> None:
        note = self.book.notes.save(None, "Old", ["x"], NoteColour.BLUE)
        self.put_body(note.id, '["milk", "eggs"]')  # as every version before levels wrote it
        old = self.book.notes.all()[0]
        self.assertEqual(old.outline(), ((0, "milk"), (0, "eggs")))
        self.assertEqual(old.body(), ((0, "milk"), (0, "eggs")))

    def test_an_odd_body_is_harmless(self) -> None:
        note = self.book.notes.save(None, "Odd", ["x"], NoteColour.BLUE)
        for body, expected in (
            ('["\\t\\t\\t\\t\\t\\tdeep", "\\t\\ttoo far"]', ((0, "deep"), (1, "too far"))),
            ('["a", 7, null]', ((0, "a"), (0, "7"), (0, "None"))),
            ('{"not": "a list"}', ((0, "not"),)),
            ("not json", ()),
            ('["x\'); DROP TABLE notes; --"]', ((0, "x'); DROP TABLE notes; --"),)),
        ):
            with self.subTest(body=body):
                self.put_body(note.id, body)
                self.assertEqual(self.book.notes.all()[0].outline(), expected)

    def test_a_note_without_a_title_is_headed_by_its_first_bullet(self) -> None:
        self.book.notes.save(None, "", ["Fruit", "apples"], NoteColour.BLUE, [0, 1])
        note = self.book.notes.all()[0]
        self.assertEqual(note.heading, "Fruit")
        self.assertEqual(note.body(), ((1, "apples"),))


if __name__ == "__main__":
    unittest.main()
