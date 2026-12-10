"""Transactions: all or nothing, nesting as savepoints, one save for a batch."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sealbox.keys import data_context
from sealbox.seal import Sealer

from numbergoup.domain.constants import DATABASE_NAME
from numbergoup.sealing import FORMAT
from numbergoup.storage import database as database_module
from numbergoup.storage.database import Database
from numbergoup.storage.script import run_script, statements


class Failure(Exception):
    """Raised inside a transaction to make it fail."""


class TransactionTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.database = Database(self.folder / DATABASE_NAME)
        self.addCleanup(self.database.close)

    def setting(self, key: str) -> str | None:
        row = self.database.connection.execute(
            "SELECT value FROM settings WHERE key = ?", (key,)
        ).fetchone()
        return None if row is None else str(row[0])

    def put(self, connection: sqlite3.Connection, key: str) -> None:
        connection.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, "yes")
        )

    def test_a_failed_transaction_changes_nothing(self) -> None:
        with self.assertRaises(Failure), self.database.transaction() as connection:
            self.put(connection, "a")
            raise Failure
        self.assertIsNone(self.setting("a"))

    def test_a_failed_inner_transaction_is_undone_alone(self) -> None:
        with self.database.transaction() as connection:
            self.put(connection, "before")
            with self.assertRaises(Failure), self.database.transaction() as inner:
                self.put(inner, "inside")
                raise Failure
            self.put(connection, "after")
        self.assertEqual(self.setting("before"), "yes")
        self.assertIsNone(self.setting("inside"))
        self.assertEqual(self.setting("after"), "yes")

    def test_an_outer_failure_undoes_what_inner_ones_did(self) -> None:
        with self.assertRaises(Failure), self.database.transaction():
            with self.database.transaction() as inner:
                self.put(inner, "inside")
            with self.database.transaction() as inner:  # a second, starting first thing
                self.put(inner, "second")
            raise Failure
        self.assertIsNone(self.setting("inside"))
        self.assertIsNone(self.setting("second"))

    def test_an_inner_transaction_first_thing_keeps_the_outer_one_whole(self) -> None:
        with self.assertRaises(Failure), self.database.transaction() as connection:
            with self.database.transaction() as inner:  # before the outer changes anything
                self.put(inner, "inside")
            self.put(connection, "after")
            raise Failure
        self.assertIsNone(self.setting("inside"), "the savepoint didn't commit on its own")

    def test_a_transaction_works_again_after_a_failure(self) -> None:
        with self.assertRaises(Failure), self.database.transaction(), self.database.transaction():
            raise Failure
        with self.database.transaction() as connection:
            self.put(connection, "later")
        self.assertEqual(self.setting("later"), "yes")


class EncryptedSaveTests(unittest.TestCase):
    def test_nested_changes_are_sealed_and_saved_once(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        sealer = Sealer(b"k" * 32, data_context("p1"), FORMAT)
        database = Database(Path(folder.name) / "data.ngu", sealer=sealer)
        self.addCleanup(database.close)
        writes = mock.Mock(wraps=database_module.write_atomically)
        with (
            mock.patch.object(database_module, "write_atomically", writes),
            database.transaction(),
        ):
            for index in range(5):
                with database.transaction() as connection:
                    connection.execute(
                        "INSERT INTO settings (key, value) VALUES (?, ?)", (f"k{index}", "v")
                    )
        self.assertEqual(writes.call_count, 1)


class ScriptTests(unittest.TestCase):
    def test_statements_on_one_line_are_split(self) -> None:
        self.assertEqual(
            statements("DROP TABLE a; DROP TABLE b;DROP TABLE c;"),
            ["DROP TABLE a;", "DROP TABLE b;", "DROP TABLE c;"],
        )

    def test_a_trigger_and_quoted_semicolons_stay_whole(self) -> None:
        script = """
            CREATE TABLE t (x TEXT);
            CREATE TRIGGER t_note AFTER INSERT ON t BEGIN
                UPDATE t SET x = x || ';' WHERE rowid = new.rowid;
                SELECT 1;
            END;
            INSERT INTO t VALUES ('a;b');
        """
        found = statements(script)
        self.assertEqual(len(found), 3)
        self.assertTrue(found[1].startswith("CREATE TRIGGER") and found[1].endswith("END;"))
        connection = sqlite3.connect(":memory:")
        self.addCleanup(connection.close)
        run_script(connection, script)
        self.assertEqual(connection.execute("SELECT x FROM t").fetchone()[0], "a;b;")

    def test_an_unfinished_script_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            statements("CREATE TRIGGER t AFTER INSERT ON x BEGIN SELECT 1;")

    def test_a_script_joins_the_open_transaction(self) -> None:
        connection = sqlite3.connect(":memory:")
        self.addCleanup(connection.close)
        connection.execute("BEGIN")
        run_script(connection, "CREATE TABLE a (x); CREATE TABLE b (y);")
        connection.rollback()
        tables = connection.execute("SELECT name FROM sqlite_master").fetchall()
        self.assertEqual(tables, [], "rolled back with the transaction: nothing was committed")


if __name__ == "__main__":
    unittest.main()
