"""Tests for encryption (vault), encrypted storage, profiles and start-up."""

from __future__ import annotations

import base64
import json
import os
import sys
import tempfile
import unittest
from dataclasses import replace
from datetime import date
from pathlib import Path
from unittest import mock

from checks import present

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sealbox.keys import KeyFile, ScryptCost, data_context, new_recovery_code
from sealbox.seal import DecryptionError, Sealer, derive_key, unseal

from numbergoup.domain.constants import DATABASE_NAME, LEGACY_JSON_NAME
from numbergoup.domain.errors import UserError
from numbergoup.profiles import (
    IMPORTED_NOTICE,
    KEY_FILE_NAME,
    LOCK_FILE_NAME,
    MAX_PASSWORD_LENGTH,
    PROFILES_FOLDER,
    REGISTRY_NAME,
    SEALED_DATABASE_NAME,
    ProfileStore,
)
from numbergoup.sealing import FORMAT
from numbergoup.service.book import Book
from numbergoup.storage.database import Database
from numbergoup.storage.lock import ProfileLock
from numbergoup.storage.old_data import (
    IMPORTED_MARKER,
    OldData,
    find_old_data,
    remove_daybook_files,
)

CHEAP = ScryptCost(n=2**10)
TODAY = date(2026, 12, 2)
KEY = bytes(range(32))
OTHER_KEY = bytes(range(1, 33))


class TempFolder(unittest.TestCase):
    """Gives each test an empty folder."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.folder = Path(self._dir.name)

    def tearDown(self) -> None:
        self._dir.cleanup()


class FormatTests(unittest.TestCase):
    def test_profiles_sealed_before_sealbox_still_open(self) -> None:
        saved = json.loads((Path(__file__).parent / "fixtures" / "vault_v1.json").read_text())
        keys = KeyFile.from_json(saved["keys_json"], FORMAT)
        data_key = base64.b64decode(saved["data_key"])
        self.assertEqual(keys.open_with_password(saved["password"]), data_key)
        self.assertEqual(keys.open_with_recovery(saved["recovery"]), data_key)
        sealer = Sealer(data_key, data_context(keys.profile_id), FORMAT)
        self.assertEqual(
            sealer.unseal(base64.b64decode(saved["data_blob"])), b"the old format still opens"
        )
        channel = base64.b64decode(saved["channel_blob"])
        self.assertEqual(unseal(b"k" * 32, channel, b"sync", FORMAT), b"channel message")
        derived = derive_key(b"s" * 32, b"salt", b"info")
        self.assertEqual(derived, base64.b64decode(saved["derived"]))


class EncryptedDatabaseTests(TempFolder):
    def open(self, key: bytes = KEY) -> Database:
        return Database(self.folder / "data.ngu", sealer=Sealer(key, data_context("p1"), FORMAT))

    def test_changes_are_saved_encrypted_and_reopen(self) -> None:
        book = Book(self.open(), clock=lambda: TODAY)
        book.journal.add(TODAY, "a private thought")
        book.set_setting("character.name", "Allo")
        book.close()
        blob = (self.folder / "data.ngu").read_bytes()
        self.assertNotIn(b"a private thought", blob)
        self.assertNotIn(b"SQLite format 3", blob)
        self.assertNotIn(b"Allo", blob)
        book = Book(self.open(), clock=lambda: TODAY)
        self.assertEqual([e.text for e in book.journal.entries_on(TODAY)], ["a private thought"])
        self.assertEqual(book.setting("character.name", None), "Allo")
        book.close()

    def test_wrong_key_does_not_open(self) -> None:
        self.open().close()
        with self.assertRaises(DecryptionError):
            self.open(OTHER_KEY)

    def test_backups_are_encrypted(self) -> None:
        database = self.open()
        backup = database.back_up(TODAY)
        self.assertIsNotNone(backup)
        assert backup is not None
        self.assertEqual(backup.suffix, ".ngu")
        self.assertIsNone(database.back_up(TODAY))
        database.close()
        plain = Sealer(KEY, data_context("p1"), FORMAT).unseal(backup.read_bytes())
        self.assertTrue(plain.startswith(b"SQLite format 3"))

    def test_on_close_runs_once(self) -> None:
        calls: list[int] = []
        database = Database(
            self.folder / "data.ngu",
            sealer=Sealer(KEY, data_context("p1"), FORMAT),
            on_close=lambda: calls.append(1),
        )
        database.close()
        self.assertEqual(calls, [1])


class ProfileTests(TempFolder):
    def setUp(self) -> None:
        super().setUp()
        self.store = ProfileStore(self.folder, cost=CHEAP)

    def create(self, name: str = "Jim", password: str = "correct horse") -> tuple[str, str]:
        database, code = self.store.create(name, password)
        database.close()
        profile = next(p for p in self.store.profiles() if p.name == name)
        return profile.id, code

    def test_create_lists_and_unlocks(self) -> None:
        self.assertEqual(self.store.profiles(), [])
        profile_id, code = self.create()
        self.create("alice")
        self.assertEqual([p.name for p in self.store.profiles()], ["alice", "Jim"])
        self.assertRegex(code, r"^([A-Z2-7]{4}-){7}[A-Z2-7]{4}$")
        folder = self.folder / PROFILES_FOLDER / profile_id
        self.assertTrue((folder / KEY_FILE_NAME).is_file())
        self.assertTrue((folder / SEALED_DATABASE_NAME).is_file())
        self.store.unlock(profile_id, "correct horse").close()
        with self.assertRaisesRegex(UserError, "isn't right"):
            self.store.unlock(profile_id, "wrong password")

    def test_names_and_passwords_are_checked(self) -> None:
        self.create("Jim")
        with self.assertRaisesRegex(UserError, "already a profile"):
            self.store.create("  jim ", "correct horse")
        with self.assertRaisesRegex(UserError, "at least 8"):
            self.store.create("Sam", "short")
        with self.assertRaisesRegex(UserError, "can't be empty"):
            self.store.create("   ", "correct horse")
        self.assertEqual(len(self.store.profiles()), 1)
        self.assertEqual(len(list((self.folder / PROFILES_FOLDER).iterdir())), 1)

    def test_profiles_have_separate_data(self) -> None:
        jim, _ = self.create("Jim")
        sam, _ = self.create("Sam")
        book = Book(self.store.unlock(jim, "correct horse"), clock=lambda: TODAY)
        book.journal.add(TODAY, "Jim's entry")
        book.close()
        book = Book(self.store.unlock(sam, "correct horse"), clock=lambda: TODAY)
        self.assertEqual(book.journal.entries_on(TODAY), [])
        book.close()

    def test_a_profile_opens_only_once_at_a_time(self) -> None:
        profile_id, _ = self.create()
        database = self.store.unlock(profile_id, "correct horse")
        with self.assertRaisesRegex(UserError, "already open"):
            self.store.unlock(profile_id, "correct horse")
        database.close()
        self.store.unlock(profile_id, "correct horse").close()

    def test_lock_is_released_explicitly_and_only_once(self) -> None:
        lock = ProfileLock(self.folder / LOCK_FILE_NAME)
        lock.release()
        lock.release()
        ProfileLock(self.folder / LOCK_FILE_NAME).release()

    def test_recover_sets_a_new_password(self) -> None:
        profile_id, code = self.create()
        with self.assertRaisesRegex(UserError, "doesn't match"):
            self.store.recover(profile_id, new_recovery_code(), "battery staple")
        with self.assertRaisesRegex(UserError, "32 letters"):
            self.store.recover(profile_id, "nope", "battery staple")
        self.store.recover(profile_id, code, "battery staple").close()
        self.store.unlock(profile_id, "battery staple").close()
        with self.assertRaises(UserError):
            self.store.unlock(profile_id, "correct horse")

    def test_change_password(self) -> None:
        profile_id, code = self.create()
        with self.assertRaisesRegex(UserError, "isn't right"):
            self.store.change_password(profile_id, "wrong password", "battery staple")
        self.store.change_password(profile_id, "correct horse", "battery staple")
        self.store.unlock(profile_id, "battery staple").close()
        self.store.recover(profile_id, code, "third password").close()

    def test_delete_needs_the_password(self) -> None:
        profile_id, _ = self.create()
        keep_id, _ = self.create("Sam")
        with self.assertRaisesRegex(UserError, "isn't right"):
            self.store.delete(profile_id, "wrong password")
        database = self.store.unlock(profile_id, "correct horse")
        with self.assertRaisesRegex(UserError, "already open"):
            self.store.delete(profile_id, "correct horse")
        database.close()
        self.store.delete(profile_id, "correct horse")
        self.assertEqual([p.id for p in self.store.profiles()], [keep_id])
        self.assertFalse((self.folder / PROFILES_FOLDER / profile_id).exists())

    def test_swapped_key_files_are_refused(self) -> None:
        jim, _ = self.create("Jim")
        sam, _ = self.create("Sam")
        profiles = self.folder / PROFILES_FOLDER
        (profiles / jim / KEY_FILE_NAME).write_bytes((profiles / sam / KEY_FILE_NAME).read_bytes())
        with self.assertRaisesRegex(UserError, "different profile"):
            self.store.unlock(jim, "correct horse")

    def test_registry_entries_with_odd_ids_are_ignored(self) -> None:
        self.create()
        path = self.folder / REGISTRY_NAME
        raw = json.loads(path.read_text(encoding="utf-8"))
        raw["profiles"].append({"id": "../../escape", "name": "Bad", "created_at": "x"})
        path.write_text(json.dumps(raw), encoding="utf-8")
        self.assertEqual([p.name for p in self.store.profiles()], ["Jim"])
        with self.assertRaises(UserError):
            self.store.unlock("../../escape", "correct horse")

    def test_import_encrypts_existing_data_and_removes_plain_copies(self) -> None:
        source = self.folder / DATABASE_NAME
        old = Book(Database(source), clock=lambda: TODAY)
        old.journal.add(TODAY, "from before")
        old.back_up()
        old.close()
        backups = self.folder / "backups"
        self.assertTrue(list(backups.glob("*.db")))
        found = find_old_data(self.folder, legacy=[])
        self.assertEqual(found, OldData(source, daybook=False))

        database, _ = self.store.create("Jim", "correct horse", import_from=found)
        self.assertEqual(database.notice, IMPORTED_NOTICE)
        book = Book(database, clock=lambda: TODAY)
        self.assertEqual([e.text for e in book.journal.entries_on(TODAY)], ["from before"])
        book.close()
        self.assertFalse(source.exists())
        self.assertEqual(list(backups.glob("*.db")), [])
        self.assertIsNone(find_old_data(self.folder, legacy=[]))


class ProfileProblemTests(TempFolder):
    """What happens when something's wrong: bad input, damaged files, failures part way."""

    def setUp(self) -> None:
        super().setUp()
        self.store = ProfileStore(self.folder, cost=CHEAP)
        database, _ = self.store.create("Jim", "correct horse")
        self.jim = self.store.profiles()[0].id
        self.bundle = self.store.link_bundle(self.jim, database)
        database.close()
        self.elsewhere = ProfileStore(self.folder / "elsewhere", cost=CHEAP)

    def test_a_password_can_be_too_long(self) -> None:
        with self.assertRaisesRegex(UserError, "too long"):
            self.store.create("Sam", "x" * (MAX_PASSWORD_LENGTH + 1))

    def test_a_damaged_registry_or_key_file_is_explained(self) -> None:
        keys = self.folder / PROFILES_FOLDER / self.jim / KEY_FILE_NAME
        keys.write_text("{not json", encoding="utf-8")
        with self.assertRaisesRegex(UserError, "can't be opened"):
            self.store.unlock(self.jim, "correct horse")
        keys.unlink()
        with self.assertRaisesRegex(UserError, "no longer exists"):
            self.store.unlock(self.jim, "correct horse")
        with self.assertRaisesRegex(UserError, "no longer exists"):
            self.store.profile("0" * 16)
        (self.folder / REGISTRY_NAME).write_text("{not json", encoding="utf-8")
        with self.assertRaisesRegex(UserError, "damaged"):
            self.store.profiles()

    def test_a_failed_create_leaves_no_folder(self) -> None:
        with (
            mock.patch.object(ProfileStore, "_write_registry", side_effect=OSError("disk full")),
            self.assertRaises(OSError),
        ):
            self.store.create("Sam", "correct horse")
        self.assertEqual(len(list((self.folder / PROFILES_FOLDER).iterdir())), 1)

    def test_a_linked_copy_opens_with_its_own_device_id(self) -> None:
        profile = self.elsewhere.add_linked(self.bundle)
        self.assertEqual(profile.name, "Jim")
        database = self.elsewhere.unlock(profile.id, "correct horse")
        self.assertEqual(database.clock.device, self.bundle.device)
        database.close()
        with self.assertRaisesRegex(UserError, "already on this device"):
            self.elsewhere.add_linked(self.bundle)

    def test_a_linked_copy_gets_a_new_name_if_the_name_is_taken(self) -> None:
        for name in ("Jim", "Jim (2)"):
            self.elsewhere.create(name, "correct horse")[0].close()
        self.assertEqual(self.elsewhere.add_linked(self.bundle).name, "Jim (3)")

    def test_a_linked_copy_with_bad_or_mismatched_keys_is_refused(self) -> None:
        with self.assertRaisesRegex(UserError, "can't be used"):
            self.elsewhere.add_linked(replace(self.bundle, keys_json="{}"))
        with self.assertRaisesRegex(UserError, "different profile"):
            self.elsewhere.add_linked(replace(self.bundle, profile_id="0" * 16))
        self.assertEqual(self.elsewhere.profiles(), [])

    def test_a_failed_link_leaves_no_folder(self) -> None:
        with (
            mock.patch.object(ProfileStore, "_write_registry", side_effect=OSError("disk full")),
            self.assertRaises(OSError),
        ):
            self.elsewhere.add_linked(self.bundle)
        self.assertFalse((self.folder / "elsewhere" / PROFILES_FOLDER / self.jim).exists())

    def test_failures_while_opening_release_the_lock(self) -> None:
        with (
            mock.patch("numbergoup.profiles.Database", side_effect=OSError("unreadable")),
            self.assertRaises(OSError),
        ):
            self.store.unlock(self.jim, "correct horse")
        self.store.unlock(self.jim, "correct horse").close()  # not left locked
        profile = self.elsewhere.add_linked(self.bundle)
        with (
            mock.patch.object(Database, "new_device", side_effect=OSError("disk full")),
            self.assertRaises(OSError),
        ):
            self.elsewhere.unlock(profile.id, "correct horse")
        database = self.elsewhere.unlock(profile.id, "correct horse")  # tries again
        self.assertEqual(database.clock.device, self.bundle.device)
        database.close()

    def test_an_import_that_doesnt_read_back_changes_nothing(self) -> None:
        source = self.folder / DATABASE_NAME
        Database(source).close()
        with (
            mock.patch.object(Sealer, "unseal", return_value=b"something else"),
            self.assertRaisesRegex(UserError, "encrypted safely"),
        ):
            self.store.create("Sam", "correct horse", import_from=OldData(source, daybook=False))
        self.assertTrue(source.exists(), "the original is kept")
        self.assertEqual([p.name for p in self.store.profiles()], ["Jim"])


class StartUpTests(TempFolder):
    def setUp(self) -> None:
        super().setUp()
        self.store = ProfileStore(self.folder, cost=CHEAP)
        self.daybook = self.folder / "Daybook" / "daybook.db"
        self.daybook.parent.mkdir()

    def make_daybook(self, text: str = "from Daybook") -> None:
        old = Book(Database(self.daybook), clock=lambda: TODAY)
        old.journal.add(TODAY, text)
        old.close()

    def journal(self, database: Database) -> list[str]:
        book = Book(database, clock=lambda: TODAY)
        texts = [e.text for e in book.journal.entries_on(TODAY)]
        book.close()
        return texts

    def test_old_json_data_is_brought_in_only_when_asked(self) -> None:
        json_file = self.folder / LEGACY_JSON_NAME
        json_file.write_text(
            json.dumps({"entries": [{"day": TODAY.isoformat(), "text": "kept"}]}),
            encoding="utf-8",
        )
        found = find_old_data(self.folder, legacy=[])
        self.assertEqual(found, OldData(json_file, daybook=False))
        self.assertFalse((self.folder / DATABASE_NAME).exists(), "finding copies nothing")
        database, _ = self.store.create("Jim", "correct horse", import_from=found)
        self.assertEqual(self.journal(database), ["kept"])

    def test_daybook_is_found_without_copying_and_brought_in_once(self) -> None:
        self.make_daybook()
        found = find_old_data(self.folder, legacy=[self.daybook])
        self.assertEqual(found, OldData(self.daybook, daybook=True))
        self.assertEqual(present(found).origin, "Daybook")
        self.assertFalse((self.folder / DATABASE_NAME).exists(), "finding copies nothing")

        database, _ = self.store.create("Jim", "correct horse", import_from=found)
        self.assertEqual(self.journal(database), ["from Daybook"])
        self.assertTrue(self.daybook.exists(), "Daybook's original is the person's to delete")
        self.assertFalse((self.folder / DATABASE_NAME).exists(), "the plain copy is gone")
        self.assertTrue((self.folder / IMPORTED_MARKER).exists())

        profile = self.store.profiles()[0]
        self.store.delete(profile.id, "correct horse")
        self.assertIsNone(
            find_old_data(self.folder, legacy=[self.daybook]),
            "starting again from no profiles doesn't bring Daybook back",
        )

    def test_a_profile_made_without_it_leaves_daybook_to_offer_again(self) -> None:
        self.make_daybook()
        database, _ = self.store.create("Jim", "correct horse")
        self.assertEqual(self.journal(database), [])
        self.assertFalse((self.folder / IMPORTED_MARKER).exists())
        self.assertEqual(len(list(self.folder.glob("*.db"))), 0, "nothing was copied")

    def test_damaged_daybook_data_is_refused_and_leaves_nothing_behind(self) -> None:
        self.daybook.write_bytes(b"not a database, or SELECT 1; DROP TABLE tasks" * 50)
        found = present(find_old_data(self.folder, legacy=[self.daybook]))
        with self.assertRaises(UserError):
            self.store.create("Jim", "correct horse", import_from=found)
        self.assertEqual(self.store.profiles(), [])
        self.assertFalse((self.folder / DATABASE_NAME).exists())
        self.assertFalse((self.folder / IMPORTED_MARKER).exists())
        self.assertTrue(self.daybook.exists())

    def test_a_daybook_import_that_fails_removes_its_plain_copy(self) -> None:
        self.make_daybook()
        found = present(find_old_data(self.folder, legacy=[self.daybook]))
        with (
            mock.patch.object(Sealer, "unseal", return_value=b"something else"),
            self.assertRaisesRegex(UserError, "encrypted safely"),
        ):
            self.store.create("Jim", "correct horse", import_from=found)
        self.assertFalse((self.folder / DATABASE_NAME).exists())
        self.assertFalse((self.folder / IMPORTED_MARKER).exists())
        self.assertTrue(self.daybook.exists())

    def test_removing_daybook_files_keeps_anything_else(self) -> None:
        self.make_daybook()
        folder = self.daybook.parent
        for name in ("daybook.sqlite3", "daybook.json.imported"):
            (folder / name).write_text("old", encoding="utf-8")
        (folder / "sounds").mkdir()
        (folder / "sounds" / "ding.wav").write_bytes(b"RIFF")
        (folder / "letter.txt").write_text("mine", encoding="utf-8")
        old = OldData(self.daybook, daybook=True)
        self.assertEqual(remove_daybook_files(old), 3)
        self.assertEqual(sorted(p.name for p in folder.iterdir()), ["letter.txt"])
        (folder / "letter.txt").unlink()
        self.make_daybook()
        remove_daybook_files(old)
        self.assertFalse(folder.exists(), "an emptied folder goes too")

    def test_finds_nothing_in_an_empty_folder(self) -> None:
        self.assertIsNone(find_old_data(self.folder, legacy=[]))

    def test_finds_the_unencrypted_database(self) -> None:
        Database(self.folder / DATABASE_NAME).close()
        self.assertEqual(
            find_old_data(self.folder, legacy=[self.daybook]),
            OldData(self.folder / DATABASE_NAME, daybook=False),
        )


if __name__ == "__main__":
    unittest.main()
