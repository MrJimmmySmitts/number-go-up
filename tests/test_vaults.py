"""Magical Locks' Vaults of the Ancients in the profile: kept on each device, relics synced."""

from __future__ import annotations

import json
import os
import sqlite3
import tempfile
import unittest
from collections.abc import Collection
from datetime import UTC, datetime
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing

from magicallocks.modes import Mode
from magicallocks.relics import RELICS
from magicallocks.vault import START, ZONE, Vault

from numbergoup.service.book import Book
from numbergoup.service.vaults import GAME, RELIC
from numbergoup.shelf.vaults import KEEP_EVERY, MOST_CHARACTERS, KeptVaults, mode_name
from numbergoup.storage.database import Database
from numbergoup.storage.ledger import LedgerStore
from numbergoup.sync.changes import changes_since

MIDDLE = (START[0] * ZONE + 30.5, START[1] * ZONE + 30.5)
NOW = datetime(2026, 12, 18, 9, 0, tzinfo=UTC)


class VaultServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.database = Database(Path(folder.name) / "profile.db")
        self.addCleanup(self.database.close)
        self.book = Book(self.database, now=lambda: NOW)
        self.vaults = self.book.vaults

    def test_a_vault_is_kept_by_mode_and_let_go(self) -> None:
        self.assertIsNone(self.vaults.form("standard"))
        self.vaults.keep("standard", '{"a": 1}')
        self.vaults.keep("zen", '{"b": 2}')
        self.vaults.keep("standard", '{"a": 3}')
        self.assertEqual(self.vaults.form("standard"), '{"a": 3}', "in place of the one before")
        self.vaults.drop("standard")
        self.assertIsNone(self.vaults.form("standard"))
        self.assertEqual(self.vaults.form("zen"), '{"b": 2}', "each mode its own")

    def test_a_vault_kept_is_never_sent_to_another_device(self) -> None:
        before = changes_since(self.database.connection)
        self.vaults.keep("standard", '{"zones": "' + "x" * 100 + '"}')
        after = changes_since(self.database.connection)
        self.assertEqual(len(after), len(before))
        self.assertFalse(any("zones" in json.dumps(change.data) for change in after))

    def test_the_table_refuses_a_vault_too_big_or_without_a_mode(self) -> None:
        with self.assertRaises(sqlite3.IntegrityError):
            self.vaults.keep("standard", "x" * (MOST_CHARACTERS + 1))
        with self.assertRaises(sqlite3.IntegrityError):
            self.vaults.keep("", "{}")

    def test_relics_are_noted_once_in_the_ledger_which_syncs(self) -> None:
        first, second = RELICS[0].key, RELICS[1].key
        self.assertEqual(self.vaults.note_relics({second, first}), sorted([first, second]))
        self.assertEqual(self.vaults.note_relics({first}), [], "never twice")
        self.assertEqual(sorted(self.vaults.relics()), sorted([first, second]))
        kinds = {change.kind for change in changes_since(self.database.connection)}
        self.assertIn("ledger", kinds, "a relic found syncs")

    def test_relics_not_known_are_never_noted_or_taken(self) -> None:
        self.assertEqual(self.vaults.note_relics({"not-a-relic"}), [])
        # From another device, hostile: unknown keys, wrong types, SQL, the wrong action.
        ledger = LedgerStore(self.database)
        for data in ({"key": "unknown"}, {"key": 7}, {"key": "'); DROP TABLE ledger; --"}, {}):
            ledger.add(GAME, RELIC, NOW, data)
        ledger.add(GAME, "other", NOW, {"key": RELICS[0].key})
        self.assertEqual(self.vaults.relics(), [])
        self.assertEqual(len(ledger.entries(GAME)), 5, "harmless: nothing dropped")


class FakeAccess:
    """The profile's vaults as a dictionary, the relics noted as a list."""

    def __init__(self) -> None:
        self.forms: dict[str, str] = {}
        self.noted: list[str] = []
        self.writes = 0

    def form(self, mode: str) -> str | None:
        return self.forms.get(mode)

    def keep(self, mode: str, form: str) -> None:
        self.forms[mode] = form
        self.writes += 1

    def drop(self, mode: str) -> None:
        self.forms.pop(mode, None)

    def note_relics(self, keys: Collection[str]) -> list[str]:
        new = sorted(set(keys) - set(self.noted))
        self.noted.extend(new)
        return new


class KeptVaultsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.access = FakeAccess()
        self.said: list[str] = []
        self.time = 0.0
        self.kept = KeptVaults(self.access, self.said.append, clock=lambda: self.time)

    def played(self, mode: Mode = Mode.STANDARD) -> Vault:
        vault = self.kept.vault(1, mode, None)
        vault.point(*MIDDLE, alt=False)
        vault.kept()
        return vault

    def test_a_vault_played_and_left_is_there_when_it_is_picked_again(self) -> None:
        vault = self.played()
        self.kept.flush()
        again = KeptVaults(self.access, self.said.append).vault(2, Mode.STANDARD, None)
        self.assertEqual(again.dissipated, vault.dissipated)
        self.assertEqual(again.traps, vault.traps)
        self.assertEqual(self.said, [])

    def test_a_vault_kept_by_magical_locks_0_7_4_opens_where_it_was_left(self) -> None:
        fixture = Path(__file__).resolve().parent / "fixtures" / "locks_vault_0.7.4.json"
        self.access.forms["standard"] = fixture.read_text(encoding="utf-8")
        vault = self.kept.vault(9, Mode.STANDARD, None)
        self.assertEqual(self.said, [], "not damaged")
        self.assertEqual(len(vault.dissipated), 46, "where it was left")
        self.assertEqual(vault.zones[START].lives, 3, "a zone played keeps its lives")
        elsewhere = next(zone for zone in vault.zones if zone != START)
        self.assertEqual(vault.zones[elsewhere].lives, 5, "the rest: 0.9's five, in Standard")
        self.assertEqual(len(vault.hoard.layout.charms), 3, "its own layout's charms")
        new = KeptVaults(FakeAccess(), self.said.append).vault(1, Mode.STANDARD, None)
        self.assertEqual(len(new.hoard.layout.charms), 4, "a new vault: the dowsing rod too")

    def test_each_mode_is_kept_by_its_name(self) -> None:
        self.played(Mode.HARDCORE)
        self.kept.flush()
        self.assertEqual(list(self.access.forms), [mode_name(Mode.HARDCORE)])
        self.assertEqual(mode_name(Mode.HARDCORE), "hardcore", "its key is empty")

    def test_play_waits_to_be_written_until_its_time_or_the_game_is_left(self) -> None:
        vault = self.played()
        self.assertEqual(self.access.writes, 0, "a touch alone waits")
        self.time = KEEP_EVERY / 2
        vault.point(MIDDLE[0] + 20, MIDDLE[1] + 20, alt=False)
        vault.kept()
        self.assertEqual(self.access.writes, 0)
        self.time = KEEP_EVERY + 1
        vault.kept()
        self.assertEqual(self.access.writes, 1, "written once it's been long enough")
        self.kept.flush()
        self.assertEqual(self.access.writes, 1, "nothing waiting: nothing written")

    def test_something_lasting_is_written_at_once(self) -> None:
        vault = self.played()
        vault.hoard.charms[next(iter(vault.hoard.charms))] += 1  # (a charm found)
        vault.kept()
        self.assertEqual(self.access.writes, 1)

    def test_a_relic_found_is_noted_once(self) -> None:
        vault = self.kept.vault(1, Mode.STANDARD, None)
        relic = next(s for s, f in vault.hoard.layout.finds.items() if f.relic)
        vault.hoard.find(relic)
        vault.kept()
        vault.kept()
        self.assertEqual(self.access.noted, [vault.hoard.layout.finds[relic].relic])

    def test_forgetting_lets_it_go_and_what_waited_is_never_written(self) -> None:
        self.played()
        self.kept.flush()
        vault = self.played()
        self.kept.forget(Mode.STANDARD)
        self.kept.flush()
        self.assertEqual(self.access.forms, {})
        self.assertEqual(self.kept.vault(2, Mode.STANDARD, None).dissipated, set())
        del vault

    def test_a_kept_vault_that_isnt_one_is_let_go_and_a_new_one_begins(self) -> None:
        hostile = {
            "not json": "{",
            "not a vault": '{"zones": "nope"}',
            "a list": "[1, 2, 3]",
            "too big": " " * (MOST_CHARACTERS + 1),
            "sql": '"\'); DROP TABLE vaults; --"',
        }
        for why, text in hostile.items():
            with self.subTest(why):
                self.said.clear()
                self.access.forms["standard"] = text
                vault = self.kept.vault(1, Mode.STANDARD, None)
                self.assertEqual(vault.dissipated, set())
                self.assertEqual(len(self.said), 1)
                self.assertIn("damaged", self.said[0])
                self.assertNotIn("standard", self.access.forms, "let go")

    def test_a_vault_not_yet_open_is_neither_read_nor_kept(self) -> None:
        from magicallocks.lock import Closed, Size

        self.access.forms["standard"] = "{"
        vault = self.kept.vault(1, Mode.STANDARD, Closed(Size.ARCHIVE, 1))
        self.assertIsNotNone(vault.closed)
        self.assertEqual(self.said, [])


if __name__ == "__main__":
    unittest.main()
