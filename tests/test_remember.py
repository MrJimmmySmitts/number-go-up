"""Tests for Remember me: one profile opened without its password, and bad keys refused."""

from __future__ import annotations

import os
import secrets
import sys
import tempfile
import unittest
from pathlib import Path

from remember_fakes import MemoryKeys
from sealbox.device import WindowsDeviceKeys
from sealbox.keys import ScryptCost

from numbergoup.domain.errors import UserError
from numbergoup.profiles import ProfileStore
from numbergoup.remember import (
    KEYS_FOLDER,
    MARKER_NAME,
    PURPOSE,
    RememberedError,
    RememberMe,
    remember_me,
)
from numbergoup.storage.database import Database

os.environ.setdefault("NUMBERGOUP_SILENT", "1")
CHEAP = ScryptCost(n=2**10)
PASSWORD = "correct horse"


class RememberMeTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.folder = Path(self._dir.name)
        self.store = ProfileStore(self.folder, cost=CHEAP)
        self.keys = MemoryKeys()
        self.remember = RememberMe(self.store, self.keys)
        database, _code = self.store.create("Ada", PASSWORD)
        assert database.profile_id is not None
        self.ada = database.profile_id
        database.close()
        database, _code = self.store.create("Bea", PASSWORD)
        assert database.profile_id is not None
        self.bea = database.profile_id
        database.close()

    def tearDown(self) -> None:
        self._dir.cleanup()

    def unlock(self, profile_id: str, *, remember: bool = True) -> None:
        self.remember.unlock(profile_id, PASSWORD, remember=remember).close()

    def opened(self) -> str | None:
        database = self.remember.open()
        if database is None:
            return None
        profile_id = database.profile_id
        database.close()
        return profile_id

    def test_nothing_is_remembered_at_first(self) -> None:
        self.assertTrue(self.remember.available)
        self.assertIsNone(self.remember.profile())
        self.assertIsNone(self.remember.open())

    def test_a_remembered_profile_opens_without_its_password(self) -> None:
        self.unlock(self.ada)
        self.assertTrue(self.remember.is_remembered(self.ada))
        self.assertEqual(self.opened(), self.ada)
        self.assertEqual(self.opened(), self.ada)  # again, next time
        self.assertEqual(set(self.keys.kept), {self.ada})
        self.assertNotIn(PASSWORD.encode(), self.keys.kept[self.ada])
        marker = (self.folder / MARKER_NAME).read_text(encoding="ascii")
        self.assertEqual(marker, self.ada)  # only the id is in the file

    def test_the_password_is_still_checked(self) -> None:
        with self.assertRaises(UserError):
            self.remember.unlock(self.ada, "wrong password", remember=True)
        self.assertIsNone(self.remember.profile())

    def test_one_profile_at_a_time(self) -> None:
        self.unlock(self.ada)
        self.unlock(self.bea)
        self.assertEqual(self.opened(), self.bea)
        self.assertEqual(set(self.keys.kept), {self.bea})

    def test_unticking_forgets_only_that_profile(self) -> None:
        self.unlock(self.ada)
        self.unlock(self.bea, remember=False)
        self.assertEqual(self.opened(), self.ada)
        self.unlock(self.ada, remember=False)
        self.assertIsNone(self.opened())
        self.assertEqual(self.keys.kept, {})

    def test_forgetting(self) -> None:
        self.unlock(self.ada)
        self.remember.forget(self.bea)  # not the remembered one: nothing changes
        self.assertTrue(self.remember.is_remembered(self.ada))
        self.remember.forget()
        self.assertIsNone(self.remember.profile())
        self.assertEqual(self.keys.kept, {})
        self.remember.forget()  # twice is fine

    def test_it_survives_a_password_change(self) -> None:
        self.unlock(self.ada)
        self.store.change_password(self.ada, PASSWORD, "a new password")
        self.assertEqual(self.opened(), self.ada)  # the data key doesn't change

    def test_a_deleted_profile_is_forgotten(self) -> None:
        self.unlock(self.ada)
        self.store.delete(self.ada, PASSWORD)
        self.assertIsNone(self.remember.profile())
        self.assertFalse((self.folder / MARKER_NAME).exists())

    def test_a_device_with_no_secret_store_never_remembers(self) -> None:
        remember = RememberMe(self.store, None)
        self.assertFalse(remember.available)
        remember.unlock(self.ada, PASSWORD, remember=True).close()
        self.assertIsNone(remember.open())
        self.assertFalse((self.folder / MARKER_NAME).exists())

    def test_a_store_that_fails_still_unlocks_and_says_so(self) -> None:
        self.keys.broken = True
        database = self.remember.unlock(self.ada, PASSWORD, remember=True)
        self.assertIn("Remember me couldn't be turned on", database.notice or "")
        database.close()
        self.assertIsNone(self.remember.profile())

    def test_a_profile_open_elsewhere_stays_remembered(self) -> None:
        self.unlock(self.ada)
        database = self.store.unlock(self.ada, PASSWORD)
        try:
            with self.assertRaises(RememberedError) as caught:
                self.remember.open()
        finally:
            database.close()
        self.assertEqual(caught.exception.profile.id, self.ada)
        self.assertIn("already open", str(caught.exception))
        self.assertEqual(self.opened(), self.ada)

    # ----- hostile: what comes back from the store or the folder -----

    def assert_falls_back(self) -> None:
        """Opening fails with a reason, the key is forgotten, and the password still works."""
        with self.assertRaises(RememberedError) as caught:
            self.remember.open()
        self.assertEqual(caught.exception.profile.id, self.ada)
        self.assertIn("Remember me was turned off", str(caught.exception))
        self.assertIsNone(self.remember.profile())
        self.assertEqual(self.keys.kept, {})
        self.assertIsNone(self.remember.open())
        self.store.unlock(self.ada, PASSWORD).close()

    def test_a_wrong_key_is_refused(self) -> None:
        self.unlock(self.ada)
        self.keys.kept[self.ada] = secrets.token_bytes(32)
        self.assert_falls_back()

    def test_another_profiles_key_is_refused(self) -> None:
        self.unlock(self.bea)
        bea_key = self.keys.kept.pop(self.bea)
        self.unlock(self.ada)
        self.keys.kept[self.ada] = bea_key
        self.assert_falls_back()

    def test_keys_of_the_wrong_size_are_refused(self) -> None:
        for key in (b"", b"\x00" * 31, b"\x00" * 33, secrets.token_bytes(1024)):
            with self.subTest(size=len(key)):
                self.unlock(self.ada)
                self.keys.kept[self.ada] = key
                self.assert_falls_back()

    def test_a_missing_key_is_refused(self) -> None:
        self.unlock(self.ada)
        self.keys.kept.clear()
        self.assert_falls_back()

    def test_a_damaged_store_is_refused(self) -> None:
        self.unlock(self.ada)
        self.keys.broken = True
        with self.assertRaises(RememberedError):
            self.remember.open()
        self.assertIsNone(self.remember.profile())  # the marker went, so it's off
        self.keys.broken = False

    def test_a_damaged_or_oversized_marker_is_ignored(self) -> None:
        marker = self.folder / MARKER_NAME
        for text in (
            b"",
            b"../../etc/passwd",
            b"'; DROP TABLE tasks; --",
            b"\xff\xfe\x00",
            self.ada.encode() * 100,
            b"0123456789abcdef",  # the right shape, but no such profile
        ):
            with self.subTest(text=text[:20]):
                marker.write_bytes(text)
                self.assertIsNone(self.remember.profile())
                self.assertIsNone(self.remember.open())
                self.assertFalse(marker.exists())


@unittest.skipIf(sys.platform != "win32", "DPAPI is only on Windows")
class WindowsRememberMeTests(unittest.TestCase):
    """The real secret store on Windows: the key is sealed to this account."""

    def test_a_profile_is_remembered_with_dpapi(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            store = ProfileStore(folder, cost=CHEAP)
            remember = remember_me(store)
            self.assertTrue(remember.available)
            database, _code = store.create("Ada", PASSWORD)
            profile_id = database.profile_id
            assert profile_id is not None
            database.close()
            remember.unlock(profile_id, PASSWORD, remember=True).close()
            kept = folder / KEYS_FOLDER / f"{profile_id}.dpapi"
            self.assertTrue(kept.is_file())
            opened = remember_me(store).open()
            assert isinstance(opened, Database)
            self.assertEqual(opened.profile_id, profile_id)
            opened.close()
            sealed = WindowsDeviceKeys(folder / KEYS_FOLDER, PURPOSE).load(profile_id)
            self.assertIsNotNone(sealed)
            damaged = bytearray(kept.read_bytes())
            damaged[len(damaged) // 2] ^= 0xFF
            kept.write_bytes(bytes(damaged))
            with self.assertRaises(RememberedError):
                remember_me(store).open()
            self.assertFalse(kept.exists())
            store.unlock(profile_id, PASSWORD).close()


if __name__ == "__main__":
    unittest.main()
