"""Tests for the six stats and moving profiles onto them (schema 8)."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from importlib import resources
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.catalogue import CATALOGUE, fixed_uid
from numbergoup.domain.journal import JOURNAL_SKILLS
from numbergoup.domain.skills import (
    DEFAULT_SKILL,
    Skill,
    skills_from_text,
    skills_to_text,
    suggest_skills,
)
from numbergoup.storage.database import Database
from numbergoup.storage.retag import RETAG_FILE, parse_retags
from numbergoup.storage.schema import SCHEMA_VERSION

S = Skill


class StatTests(unittest.TestCase):
    def test_the_six_stats(self) -> None:
        self.assertEqual(
            [(s.label, s.short) for s in Skill],
            [("Might", "MGT"), ("Vigour", "VIG"), ("Wits", "WIT"), ("Hearth", "HRT"),
             ("Spirit", "SPR"), ("Kinship", "KIN")],
        )  # fmt: skip
        self.assertTrue(all(s.blurb for s in Skill))
        self.assertIs(DEFAULT_SKILL, S.HEARTH)
        self.assertEqual(JOURNAL_SKILLS, (S.SPIRIT,))

    def test_the_stored_keys_are_the_first_names(self) -> None:
        # Saved data and older synced copies use these; they must never change.
        self.assertEqual(
            {s.value: s for s in Skill},
            {"strength": S.MIGHT, "constitution": S.VIGOUR, "intelligence": S.WITS,
             "dexterity": S.HEARTH, "wisdom": S.SPIRIT, "charisma": S.KINSHIP},
        )  # fmt: skip
        self.assertEqual(skills_from_text("dexterity,wisdom"), (S.HEARTH, S.SPIRIT))
        self.assertEqual(skills_to_text([S.KINSHIP, S.MIGHT]), "strength,charisma")

    def test_guessing_from_a_title(self) -> None:
        self.assertEqual(suggest_skills("Go for a run"), (S.MIGHT,))
        self.assertEqual(suggest_skills("Pay the electricity bill"), (S.HEARTH,))
        self.assertEqual(suggest_skills("Meditate before bed"), (S.VIGOUR, S.SPIRIT))
        self.assertEqual(suggest_skills("Call mum"), (S.KINSHIP,))
        self.assertEqual(suggest_skills("Study for the exam"), (S.WITS,))

    def test_every_catalogue_task_has_a_stat(self) -> None:
        self.assertTrue(all(item.skills for item in CATALOGUE))
        by_title = {item.title: item for item in CATALOGUE}
        self.assertEqual(by_title["Check your budget and spending"].skills, (S.HEARTH,))
        self.assertEqual(by_title["Meditate for ten minutes"].skills, (S.SPIRIT,))
        self.assertEqual(by_title["Do something creative"].skills, (S.SPIRIT,))
        self.assertEqual(by_title["Do the dishes"].skills, (S.HEARTH,))


class RetagTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.path = Path(self._dir.name) / "book.db"

    def tearDown(self) -> None:
        self._dir.cleanup()

    def retags(self) -> list[tuple[str, frozenset[Skill], tuple[Skill, ...]]]:
        text = resources.files("numbergoup").joinpath("data", RETAG_FILE).read_text("utf-8")
        return parse_retags(text)

    def test_the_retag_list_changes_every_task_it_names(self) -> None:
        retags = self.retags()
        self.assertGreater(len(retags), 100)
        for title, before, after in retags:
            self.assertNotEqual(before, frozenset(after), title)

    def skills_of(self, database: Database, title: str) -> tuple[Skill, ...]:
        row = database._conn.execute(
            "SELECT skills FROM tasks WHERE uid = ?", (fixed_uid(title),)
        ).fetchone()
        return skills_from_text(row[0])

    def test_an_older_profile_gets_the_new_stats_unless_it_changed_them(self) -> None:
        database = Database(self.path)
        conn = database._conn
        old = {
            "Check the budget": "wisdom",  # Wisdom then: Hearth now
            "Sketch for 10 minutes": "dexterity",  # Dexterity then: Spirit now
            "Play a sport for an hour": "charisma",  # changed by the user: kept
        }
        with conn:  # built-in tasks of the time, which have since left the default tasks
            for title, skills in old.items():
                conn.execute(
                    "INSERT INTO tasks (uid, title, rarity, skills, created_at)"
                    " VALUES (?, ?, 'common', ?, '2026-11-01T09:00:00')",
                    (fixed_uid(title), title, skills),
                )
            conn.execute("PRAGMA user_version = 7")
        database.close()

        database = Database(self.path)
        try:
            self.assertEqual(self.skills_of(database, "Check the budget"), (S.HEARTH,))
            self.assertEqual(self.skills_of(database, "Sketch for 10 minutes"), (S.SPIRIT,))
            self.assertEqual(self.skills_of(database, "Play a sport for an hour"), (S.KINSHIP,))
            version = database._conn.execute("PRAGMA user_version").fetchone()[0]
            self.assertEqual(version, SCHEMA_VERSION)
        finally:
            database.close()


if __name__ == "__main__":
    unittest.main()
