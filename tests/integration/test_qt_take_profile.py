"""Tests for the login window's "Add a profile from a phone", offscreen over localhost."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from typing import TYPE_CHECKING
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # the tests' helpers
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # the app

try:
    from PySide6.QtWidgets import QApplication, QPushButton
    from test_qt_phone_link import QtTestCase
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]
    QtTestCase = unittest.TestCase  # type: ignore[assignment,misc]

from checks import present
from sealbox.keys import ScryptCost

from numbergoup.profiles import ProfileStore
from numbergoup.sync.channel import ProtocolError
from numbergoup.sync.client import give_to
from numbergoup.sync.pairing import LinkBundle, new_code, normalise_code

if TYPE_CHECKING:
    from numbergoup.ui_qt.profile_taker import ProfileTaker
    from numbergoup.ui_qt.windows.login import LoginWindow

CHEAP = ScryptCost(n=2**10)
PASSWORD = "correct horse battery"  # a test profile's password
LOCAL = "127.0.0.1"


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class TakeProfileTests(QtTestCase):
    def setUp(self) -> None:
        from numbergoup.ui_qt.profile_taker import ProfileTaker
        from numbergoup.ui_qt.windows.login import LoginWindow

        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        root = Path(self._dir.name)
        phone = ProfileStore(root / "phone", cost=CHEAP)
        database, _code = phone.create("Allo", PASSWORD)
        self.addCleanup(database.close)
        self.profile_id = phone.profiles()[0].id
        self.bundle: LinkBundle = phone.link_bundle(self.profile_id, database, sender_name="Pixel")
        self.store = ProfileStore(root / "computer", cost=CHEAP)
        self.takers: list[ProfileTaker] = []

        def taker() -> ProfileTaker:
            made = ProfileTaker(
                self.store, name="Desk", host=LOCAL, port=0, find_port=0, parent=self.window
            )
            self.takers.append(made)
            return made

        self.window: LoginWindow = LoginWindow(self.store, taker=taker)
        self.window.show()
        self.addCleanup(self.window.close)

    def click(self, text: str) -> None:
        buttons = [b for b in self.window.findChildren(QPushButton) if b.isVisible()]
        next(b for b in buttons if b.text() == text).click()
        self.app.processEvents()

    def code(self) -> str:
        return normalise_code(self.window.take.code.text())

    def port(self) -> int:
        return self.takers[-1].port

    def test_a_phone_gives_its_profile_from_the_first_run_page(self) -> None:
        self.click("Made a profile on your phone? Add it")
        self.assertIn("type its address there: 127.0.0.1", self.window.take.address.text())
        self.assertIn("Works once", present(self.window.take.countdown).text())
        code, port = self.code(), self.port()
        name = self.in_background(lambda: give_to(LOCAL, port, code, self.bundle, "Pixel").name)
        self.assertEqual(name, "Desk")
        self.pump_until(lambda: "Added Allo from Pixel" in self.window.message(), "the profile")
        self.assertEqual([p.id for p in self.store.profiles()], [self.profile_id])
        self.assertFalse(self.takers[-1].running, "it stops listening once it has it")
        database = self.store.unlock(self.profile_id, PASSWORD)
        self.addCleanup(database.close)
        from numbergoup.service.book import Book

        self.assertEqual([p.name for p in Book(database).linked_devices()], ["Pixel"])

    def test_a_wrong_code_uses_it_up_and_new_code_and_back_work(self) -> None:
        self.click("Made a profile on your phone? Add it")
        port = self.port()
        with self.assertRaises(ProtocolError):
            self.in_background(lambda: give_to(LOCAL, port, new_code(), self.bundle, "Guesser"))
        self.pump_until(lambda: "New code to try again" in self.window.message(), "the failure")
        self.assertEqual(self.window.take.code.text(), "—")
        self.click("New code")
        self.assertNotEqual(self.window.take.code.text(), "—")
        self.window.take.taker.failed.emit("Wobbly Wi-Fi.")  # type: ignore[union-attr]
        self.app.processEvents()
        self.assertEqual(self.window.message(), "Wobbly Wi-Fi.", "a code still showing stays")
        self.click("← Back")
        self.assertIsNone(self.window.take.taker)
        self.assertFalse(self.takers[-1].running)

    def test_the_code_expires_and_listening_can_fail(self) -> None:
        self.click("Made a profile on your phone? Add it")
        with mock.patch.object(type(self.takers[-1]), "seconds_left", 0.0):
            self.window.take.show_countdown()
        self.assertIn("expired", self.window.message())
        self.click("← Back")
        with mock.patch(
            "numbergoup.ui_qt.profile_taker.ProfileTaker.offer", side_effect=OSError("busy")
        ):
            self.click("Made a profile on your phone? Add it")
        self.assertIn("couldn't listen for the phone: busy", self.window.message())

    def test_the_picker_offers_it_too_and_closing_stops_listening(self) -> None:
        database, _code = self.store.create("Bea", PASSWORD)
        database.close()
        self.window.show_picker()
        self.click("Add a profile from a phone")
        self.assertTrue(self.takers[-1].running)
        self.window.close()
        self.assertFalse(self.takers[-1].running)
        self.window.take.show_countdown()  # nothing showing: nothing to do


if __name__ == "__main__":
    unittest.main()
