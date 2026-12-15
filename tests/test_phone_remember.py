"""Tests for Remember me on the phone: the companion, the login screen and the Keystore's adapter.

The screens use a stand-in page (see ``phone_fakes``); the Keystore is a
dictionary (``remember_fakes``), and Flet's storage a stand-in that answers at once.
"""

from __future__ import annotations

import asyncio
import base64
import os
import sys
import tempfile
import unittest
from concurrent.futures import Future
from datetime import date
from pathlib import Path
from typing import Any

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import flet as ft
    from phone_fakes import FakeHost, find
except ImportError:  # the phone UI is optional on the desktop
    ft = None  # type: ignore[assignment]

from checks import present
from remember_fakes import MemoryKeys
from sealbox.device import MAX_SECRET, DeviceKeyError
from sealbox.keys import ScryptCost

from numbergoup.remember import RememberedError
from numbergoup.ui_mobile.companion import Companion

TODAY = date(2026, 12, 15)
PASSWORD = "correct horse battery"
QUICK = ScryptCost(n=2**10)


class CompanionRememberTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.folder = Path(self._dir.name)
        self.keys = MemoryKeys()
        self.companion = self.new_companion()
        self.companion.create("Allo", PASSWORD)
        self.profile_id = present(self.companion.profile).id
        self.companion.lock()

    def new_companion(self) -> Companion:
        companion = Companion(self.folder, cost=QUICK, clock=lambda: TODAY)
        companion.use_device_keys(self.keys)
        self.addCleanup(companion.lock)
        return companion

    def test_nothing_is_remembered_without_a_key_store(self) -> None:
        companion = Companion(self.folder, cost=QUICK, clock=lambda: TODAY)
        self.addCleanup(companion.lock)
        self.assertFalse(companion.remember.available)
        companion.unlock(self.profile_id, PASSWORD, remember=True)
        companion.lock()
        self.assertFalse(companion.open_remembered())

    def test_a_remembered_profile_opens_without_its_password(self) -> None:
        self.companion.unlock(self.profile_id, PASSWORD, remember=True)
        self.companion.lock()
        later = self.new_companion()  # the app started again
        self.assertTrue(later.open_remembered())
        self.assertEqual(present(later.profile).id, self.profile_id)
        later.lock()
        remove_key = later.forget_remembered()  # Lock does this too
        self.assertFalse(later.open_remembered(), "off at once")
        remove_key()  # (in the background)
        self.assertFalse(later.open_remembered())
        self.assertEqual(self.keys.kept, {})

    def test_unlocking_unticked_does_not_remember(self) -> None:
        self.companion.unlock(self.profile_id, PASSWORD)
        self.companion.lock()
        self.assertFalse(self.new_companion().open_remembered())

    def test_a_bad_key_falls_back_to_the_password(self) -> None:
        self.companion.unlock(self.profile_id, PASSWORD, remember=True)
        self.companion.lock()
        self.keys.kept[self.profile_id] = b"\x07" * 32
        with self.assertRaises(RememberedError) as caught:
            self.new_companion().open_remembered()
        self.assertIn("Unlock with your password", str(caught.exception))
        self.assertEqual(self.keys.kept, {})
        self.companion.unlock(self.profile_id, PASSWORD)


@unittest.skipIf(ft is None, "Flet isn't installed")
class LoginRememberTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.companion = Companion(Path(self._dir.name), cost=QUICK, clock=lambda: TODAY)
        self.addCleanup(self.companion.lock)
        self.companion.create("Allo", PASSWORD)
        self.profile_id = present(self.companion.profile).id
        self.companion.lock()
        self.host = FakeHost(self.companion)

    def test_the_box_is_hidden_where_the_phone_cannot_keep_a_key(self) -> None:
        from numbergoup.ui_mobile.views.login_view import login_screen

        box = find(login_screen(self.host), ft.Checkbox)
        self.assertFalse(box.visible)

    def test_ticking_the_box_remembers_the_profile(self) -> None:
        from numbergoup.ui_mobile.views.login_view import login_screen

        keys = MemoryKeys()
        self.companion.use_device_keys(keys)
        screen = login_screen(self.host)
        box = find(screen, ft.Checkbox)
        self.assertTrue(box.visible)
        self.assertFalse(box.value, "off unless asked for")
        self.assertIn("never your password", box.tooltip)
        box.value = True
        find(screen, ft.TextField, label="Password").value = PASSWORD
        find(screen, ft.FilledButton).on_click(None)
        self.assertEqual(self.host.shown[-1], ("main",))
        self.assertEqual(set(keys.kept), {self.profile_id})
        self.companion.lock()
        self.assertTrue(find(login_screen(self.host), ft.Checkbox).value, "shows it's on")


class _Page:
    """A stand-in for Flet's page: ``run_task`` runs the coroutine at once."""

    def run_task(self, method: Any, *args: object) -> Future[Any]:
        future: Future[Any] = Future()
        try:
            future.set_result(asyncio.run(method(*args)))
        except Exception as error:  # noqa: BLE001 - handed on through the future, as Flet does
            future.set_exception(error)
        return future


class _Storage:
    """A stand-in for Flet's secure storage: a dictionary, or broken."""

    def __init__(self) -> None:
        self.kept: dict[str, object] = {}
        self.broken = False

    async def set(self, key: str, value: object) -> None:
        self.kept[key] = value

    async def get(self, key: str) -> object:
        if self.broken:
            raise RuntimeError("PlatformException: the Keystore was reset")
        return self.kept.get(key)

    async def remove(self, key: str) -> None:
        self.kept.pop(key, None)


@unittest.skipIf(ft is None, "Flet isn't installed")
class FletDeviceKeysTests(unittest.TestCase):
    def setUp(self) -> None:
        from numbergoup.ui_mobile.device_keys import FletDeviceKeys

        self.keys = FletDeviceKeys(_Page())  # type: ignore[arg-type]
        self.storage = _Storage()
        self.keys._storage = self.storage  # type: ignore[assignment]  # stand-in

    def test_a_secret_is_kept_as_base64_under_its_own_prefix(self) -> None:
        from numbergoup.ui_mobile.device_keys import PREFIX

        self.assertIsNone(self.keys.load("abc"))
        self.keys.save("abc", b"\x01" * 32)
        self.assertEqual(
            self.storage.kept, {PREFIX + "abc": base64.b64encode(b"\x01" * 32).decode()}
        )
        self.assertEqual(self.keys.load("abc"), b"\x01" * 32)
        self.keys.forget("abc")
        self.assertEqual(self.storage.kept, {})

    def test_hostile_stored_values_are_refused(self) -> None:
        from numbergoup.ui_mobile.device_keys import PREFIX

        for value, reason in (
            (12345, "size"),
            ("", "size"),
            ("not base64!", "damaged"),
            ("é", "damaged"),
            ("A" * (4 * MAX_SECRET), "size"),
            (base64.b64encode(b"\0" * (MAX_SECRET + 3)).decode(), "size"),
        ):
            with self.subTest(value=str(value)[:12]):
                self.storage.kept[PREFIX + "abc"] = value
                with self.assertRaisesRegex(DeviceKeyError, reason):
                    self.keys.load("abc")

    def test_a_failing_store_or_bad_name_is_refused(self) -> None:
        self.storage.broken = True
        with self.assertRaisesRegex(DeviceKeyError, "couldn't be used"):
            self.keys.load("abc")
        with self.assertRaises(ValueError):
            self.keys.load("../other")

    def test_it_is_never_waited_for_on_the_screens_loop(self) -> None:
        async def on_the_loop() -> None:
            self.keys.load("abc")

        with self.assertRaisesRegex(DeviceKeyError, "background"):
            asyncio.run(on_the_loop())


if __name__ == "__main__":
    unittest.main()
