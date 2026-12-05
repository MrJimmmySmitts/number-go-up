"""Tests for a profile made on the phone: creating it, and giving it to a computer.

The computer's receiver runs on its own thread over localhost; the phone's
screens use a stand-in page (see ``phone_fakes``).
"""

from __future__ import annotations

import os
import sys
import tempfile
import threading
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import flet as ft
    from phone_fakes import FakeHost, find, fire, texts
except ImportError:  # the phone UI is optional on the desktop
    ft = None  # type: ignore[assignment]

from sealbox.keys import ScryptCost

from numbergoup.domain.errors import UserError
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.sync.discovery import TakingResponder
from numbergoup.sync.pairing import LinkBundle, format_code
from numbergoup.sync.receiver import ProfileReceiver
from numbergoup.ui_mobile.companion import Companion
from numbergoup.ui_mobile.companion_parts.linking import NOT_TAKING
from numbergoup.ui_mobile.companion_parts.open_profile import COMPUTER_SETTING

TODAY = date(2026, 12, 3)
PASSWORD = "correct horse battery"  # a test profile's password
QUICK = ScryptCost(n=2**10)
LOCAL = "127.0.0.1"
FIND_TAKER = "numbergoup.ui_mobile.companion_parts.linking.find_taker"  # (to fake)


class PhoneProfileTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        root = Path(self._dir.name)
        self.computer = ProfileStore(root / "computer", cost=QUICK)
        self.received = threading.Event()
        self.receiver = ProfileReceiver(
            "Desk",
            self.computer.add_linked,
            host=LOCAL,
            on_received=lambda _bundle, _phone: self.received.set(),
        )
        self.receiver.start()
        self.addCleanup(self.receiver.stop)
        self.responder = TakingResponder(
            "Desk", self.receiver.port, host=LOCAL, port=0, taking=lambda: True
        )
        self.responder.start()
        self.addCleanup(self.responder.stop)
        self.companion = Companion(
            root / "phone",
            name="Pixel",
            cost=QUICK,
            clock=lambda: TODAY,
            targets=(LOCAL,),
            find_port=self.responder.port,
            find_seconds=3.0,
        )
        self.addCleanup(self.companion.lock)


class CompanionTests(PhoneProfileTestCase):
    def test_creating_opens_the_profile_and_gives_the_recovery_key(self) -> None:
        code = self.companion.create("Allo", PASSWORD)
        self.assertRegex(code, r"^[0-9A-Z]{4}(-[0-9A-Z]{4})+$")
        self.assertIsNotNone(self.companion.profile)
        self.assertEqual(self.companion.profile.name, "Allo")  # type: ignore[union-attr]
        self.assertTrue(self.companion.today().daily, "the starter tasks are there")
        self.companion.lock()
        self.companion.unlock(self.companion.profiles()[0].id, PASSWORD)
        with self.assertRaises(UserError):
            self.companion.create("allo", PASSWORD)  # names are unique, ignoring case

    def test_giving_the_profile_to_a_computer(self) -> None:
        self.companion.create("Allo", PASSWORD)
        self.companion.add_journal("Made on the phone")
        code = format_code(self.receiver.offer().code).lower()  # typed loosely
        self.assertEqual(self.companion.give(code), "Desk")
        self.assertTrue(self.received.wait(10))
        profile_id = self.companion.profiles()[0].id
        self.assertEqual([p.id for p in self.computer.profiles()], [profile_id])
        database = self.computer.unlock(profile_id, PASSWORD)
        self.addCleanup(database.close)
        desk = Book(database)
        self.assertEqual([p.name for p in desk.linked_devices()], ["Pixel"])
        self.assertIn("Made on the phone", [e.text for e in desk.journal.entries_on(TODAY)])

        def phone_view(book: Book) -> tuple[list[str], object]:
            return [p.name for p in book.linked_devices()], book.setting(COMPUTER_SETTING, "")

        names, remembered = self.companion._with_book(phone_view)
        self.assertEqual(names, ["Desk"], "the phone knows the computer has it all")
        self.assertEqual(remembered, f"{LOCAL}:47474")

    def test_problems_giving_are_explained(self) -> None:
        with self.assertRaisesRegex(UserError, "A pairing code is"):
            self.companion.give("nope")
        with self.assertRaisesRegex(UserError, "Unlock a profile first"):
            self.companion.give("ABCDE-FGHJK")
        self.companion.create("Allo", PASSWORD)
        with self.assertRaisesRegex(UserError, "expired"):
            self.companion.give("ABCDE-FGHJK")  # no code showing on the computer
        self.receiver.offer()
        with self.assertRaisesRegex(UserError, "Check the code"):
            self.companion.give("ABCDE-FGHJK")  # a wrong one
        self.companion.give(self.receiver.offer().code)
        self.assertTrue(self.received.wait(10))
        with self.assertRaisesRegex(UserError, "already on this device"):
            self.companion.give(self.receiver.offer().code)
        with (
            mock.patch(FIND_TAKER, return_value=None),
            self.assertRaisesRegex(UserError, "Add a profile from a phone"),
        ):
            self.companion.give(self.receiver.offer().code, address="192.168.1.20")
        self.assertIn("Add a profile from a phone", NOT_TAKING)
        with (
            mock.patch(FIND_TAKER, return_value=(LOCAL, 1, "Desk")),
            self.assertRaisesRegex(UserError, "Couldn't reach the computer"),
        ):
            self.companion.give(self.receiver.offer().code)

    def test_a_bundle_names_the_phone(self) -> None:
        self.companion.create("Allo", PASSWORD)
        bundles: list[LinkBundle] = []
        real = self.companion.store.link_bundle

        def spy(*args: object, **kwargs: object) -> LinkBundle:
            bundles.append(real(*args, **kwargs))  # type: ignore[arg-type]
            return bundles[-1]

        with mock.patch.object(self.companion.store, "link_bundle", side_effect=spy):
            self.companion.give(self.receiver.offer().code)
        self.assertEqual(bundles[0].sender_name, "Pixel")


@unittest.skipIf(ft is None, "Flet isn't installed")
class ScreenTests(PhoneProfileTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.host = FakeHost(self.companion)

    def test_creating_a_profile_then_saving_its_key(self) -> None:
        from numbergoup.ui_mobile.views.create_view import create_screen

        screen = create_screen(self.host)
        fields = [node for node in _walk(screen) if isinstance(node, ft.TextField)]
        name, password, again = fields
        name.value, password.value, again.value = "Allo", PASSWORD, "different"
        button = find(screen, ft.FilledButton)
        button.on_click(None)
        self.assertIn("The passwords don't match.", texts(screen))
        again.value = PASSWORD
        fire(again.on_submit)
        self.assertIn("Save your recovery key", texts(screen))
        self.assertIsNotNone(self.companion.profile)
        find(screen, ft.FilledButton).on_click(None)  # Continue, not ticked
        self.assertIn("Tick the box", " ".join(texts(screen)))
        find(screen, ft.Checkbox).value = True
        find(screen, ft.FilledButton).on_click(None)
        self.assertEqual(self.host.shown[-1], ("main",))

    def test_a_failed_create_lets_you_try_again(self) -> None:
        from numbergoup.ui_mobile.views.create_view import create_screen

        screen = create_screen(self.host)
        name, password, again = [n for n in _walk(screen) if isinstance(n, ft.TextField)]
        name.value, password.value, again.value = "Allo", "short", "short"
        button = find(screen, ft.FilledButton)
        button.on_click(None)
        self.assertTrue(self.host.toasts, "the problem is shown")
        self.assertFalse(button.disabled)
        find(screen, ft.TextButton).on_click(None)
        self.assertEqual(self.host.shown[-1][0], "login")

    def test_giving_from_the_screen(self) -> None:
        from numbergoup.ui_mobile.views.give_view import give_screen

        self.companion.create("Allo", PASSWORD)
        screen = give_screen(self.host)
        code = next(n for n in _walk(screen) if isinstance(n, ft.TextField))
        code.value = "nope"
        button = find(screen, ft.FilledButton)
        button.on_click(None)
        self.assertIn("A pairing code is", self.host.toasts[-1])
        self.assertFalse(button.disabled)
        code.value = self.receiver.offer().code
        fire(code.on_submit)
        self.assertEqual(self.host.shown[-1], ("main",))
        self.assertIn("Added to Desk", self.host.toasts[-1])
        find(screen, ft.TextButton).on_click(None)
        self.assertEqual(self.host.shown[-1], ("main",))

    def test_the_welcome_and_login_screens_offer_making_a_profile(self) -> None:
        from numbergoup.ui_mobile.views.login_view import login_screen

        welcome = login_screen(self.host)
        find(welcome, ft.FilledButton).on_click(None)
        self.assertEqual(self.host.shown[-1], ("create",))
        find(welcome, ft.OutlinedButton).on_click(None)
        self.assertEqual(self.host.shown[-1], ("link",))
        self.companion.create("Allo", PASSWORD)
        self.companion.lock()
        login = login_screen(self.host)
        buttons = [n for n in _walk(login) if isinstance(n, ft.TextButton)]
        for button in buttons:
            fire(button.on_click)
        self.assertEqual(self.host.shown[-2:], [("create",), ("link",)])


def _walk(control: object) -> list[object]:
    from phone_fakes import walk

    return walk(control)


if __name__ == "__main__":
    unittest.main()
