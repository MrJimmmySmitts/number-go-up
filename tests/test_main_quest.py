"""Tests for the Main Quest: picking it, what it shows, and it syncing as a shared setting."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
from checks import import_quest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.domain.errors import UserError
from numbergoup.domain.settings import MAIN_QUEST, is_shared
from numbergoup.service.book import Book
from numbergoup.storage.database import Database
from numbergoup.sync.changes import Change

THURSDAY = date(2026, 12, 10)
CART = "# Launch the cart\n## Advice\n- [ ] Book a mentor\n- [ ] Call the council\n"
IT = "# Plan the IT side\n## Setup\n- [ ] Register an ABN\n"


class MainQuestTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.books = []
        for name in ("computer", "phone"):
            database = Database(Path(self._dir.name) / f"{name}.db")
            self.addCleanup(database.close)
            self.books.append(Book(database, clock=lambda: THURSDAY))
        self.book = self.books[0]
        self.board = self.book.quest_board
        self.cart = import_quest(self.board, CART).quest.id
        self.it = import_quest(self.board, IT).quest.id

    def test_none_until_one_is_picked_then_it_comes_first(self) -> None:
        self.assertIsNone(self.board.main())
        self.assertTrue(self.board.set_main(self.it))
        main = self.board.main()
        assert main is not None
        self.assertEqual(main.quest.id, self.it)
        self.assertTrue(self.board.is_main(self.it))
        self.assertFalse(self.board.is_main(self.cart))
        self.assertEqual(self.board.board()[0].quest.id, self.it)
        self.assertFalse(self.board.set_main(None))
        self.assertIsNone(self.board.main())

    def test_a_finished_or_deleted_quest_is_no_longer_the_main_quest(self) -> None:
        self.board.set_main(self.it)
        (step,) = self.board.quest(self.it).steps
        self.board.tick(step.id)
        self.assertIsNone(self.board.main(), "finished")
        with self.assertRaises(UserError):
            self.board.set_main(self.it)
        self.board.set_main(self.cart)
        self.board.delete(self.cart)
        self.assertIsNone(self.board.main(), "deleted")
        with self.assertRaises(UserError):
            self.board.set_main(self.cart)

    def test_it_syncs_and_a_hostile_value_is_harmless(self) -> None:
        self.assertTrue(is_shared(MAIN_QUEST))
        self.board.set_main(self.cart)
        phone = self.books[1]
        phone.merge(self.book.changes_since())
        main = phone.quest_board.main()
        assert main is not None
        self.assertEqual(main.quest.title, "Launch the cart")
        hostile = ('{"uid": 1}', "[1]", "'; DROP TABLE settings; --", "x" * 5000)
        for count, value in enumerate(hostile):
            stamp = f"19000000000{count:02d}-0000-00000000000000ff"
            result = phone.merge([Change("setting", MAIN_QUEST, stamp, {"value": value})])
            self.assertEqual(result.applied + result.rejected, 1)
            self.assertIsNone(phone.quest_board.main(), value)
        self.assertEqual(len(phone.quest_board.board()), 2)


if __name__ == "__main__":
    unittest.main()
