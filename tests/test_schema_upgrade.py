"""Every old schema, brought up to date, ends the same as a profile made today.

Each fixture in ``tests/fixtures/schema_v*.sql`` is a profile's database as an older
version left it. A real profile is made once and migrated ever after, so a migration that
leaves a column, default, index or trigger different from a new profile's would show only
on the old profiles: this compares them, table by table.
"""

from __future__ import annotations

import os
import sqlite3
import tempfile
import unittest
from dataclasses import dataclass
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing

from numbergoup.domain.constants import DATABASE_NAME
from numbergoup.storage.database import Database
from numbergoup.storage.schema import SCHEMA_VERSION

FIXTURES = sorted(
    (Path(__file__).resolve().parent / "fixtures").glob("schema_v*.sql"),
    key=lambda path: int(path.stem.removeprefix("schema_v")),
)

Columns = frozenset[tuple[object, ...]]


@dataclass(frozen=True)
class Shape:
    """A database's tables and its other objects (indexes, triggers, views).

    Each column is its type, not-null, default and key, in a set, so the order columns
    were added in doesn't matter.
    """

    tables: dict[str, Columns]
    others: dict[str, frozenset[str]]


def _names(connection: sqlite3.Connection, kind: str) -> list[str]:
    query = "SELECT name FROM sqlite_master WHERE type = ? AND name NOT LIKE 'sqlite_%'"
    return [row[0] for row in connection.execute(query, (kind,))]


def shape(connection: sqlite3.Connection) -> Shape:
    """Return the shape of the database ``connection`` is open on."""
    tables: dict[str, Columns] = {}
    for name in _names(connection, "table"):
        columns = connection.execute(f'PRAGMA table_info("{name}")').fetchall()
        tables[name] = frozenset(
            (column, kind.upper(), notnull, default, key)
            for _, column, kind, notnull, default, key in columns
        )
    others = {kind: frozenset(_names(connection, kind)) for kind in ("index", "trigger", "view")}
    return Shape(tables, others)


def opened(folder: Path, fixture: Path | None) -> Shape:
    """Return the shape of the database made from ``fixture`` (or a new one), once opened."""
    path = folder / DATABASE_NAME
    if fixture is not None:
        raw = sqlite3.connect(path)
        raw.executescript(fixture.read_text(encoding="utf-8"))
        if raw.execute("PRAGMA user_version").fetchone()[0] == 0:
            # The earliest fixtures were saved without their version: it's in the name.
            raw.execute(f"PRAGMA user_version = {int(fixture.stem.removeprefix('schema_v'))}")
        raw.close()
    database = Database(path)
    try:
        version = database.connection.execute("PRAGMA user_version").fetchone()[0]
        if version != SCHEMA_VERSION:
            raise AssertionError(f"opened at schema {version}, not {SCHEMA_VERSION}")
        return shape(database.connection)
    finally:
        database.close()


class SchemaUpgradeTests(unittest.TestCase):
    """Old profiles end where new ones start."""

    def test_there_is_a_fixture_for_every_schema_since_9(self) -> None:
        versions = [int(path.stem.removeprefix("schema_v")) for path in FIXTURES]
        self.assertEqual(versions, list(range(9, SCHEMA_VERSION)))

    def test_every_old_schema_ends_like_a_new_one(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            fresh = opened(Path(folder), None)
        for fixture in FIXTURES:
            with self.subTest(fixture=fixture.name), tempfile.TemporaryDirectory() as folder:
                old = opened(Path(folder), fixture)
                self.assertEqual(sorted(old.tables), sorted(fresh.tables))
                for table, columns in fresh.tables.items():
                    self.assertEqual(old.tables[table], columns, table)
                self.assertEqual(old.others, fresh.others)


if __name__ == "__main__":
    unittest.main()
