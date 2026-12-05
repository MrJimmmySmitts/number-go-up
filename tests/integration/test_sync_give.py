"""Tests for giving a computer a profile made on the phone (``sync.receiver``), over localhost.

The computer's receiver runs on its own thread, the phone on this one.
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
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # the tests' helpers
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # the app

from sealbox.keys import ScryptCost
from test_sync_wifi import End, Ticks, content

from numbergoup.domain.errors import UserError
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.sync.channel import ProtocolError
from numbergoup.sync.client import give_to, pair_with, sync_with
from numbergoup.sync.discovery import TakingResponder, find_taker
from numbergoup.sync.handshake import RefusedError
from numbergoup.sync.pairing import Invite, LinkBundle, new_code
from numbergoup.sync.receiver import EXPIRED, NOT_GIVING, ProfileReceiver
from numbergoup.sync.server import SyncServer

TODAY = date(2026, 12, 3)
PASSWORD = "correct horse battery"  # a test profile's password
QUICK = ScryptCost(n=2**10)
LOCAL = "127.0.0.1"


class GiveTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)  # last: after everything is closed
        self.root = Path(self._dir.name)
        patcher = mock.patch("numbergoup.domain.clock.wall_millis", Ticks())
        patcher.start()
        self.addCleanup(patcher.stop)
        store = ProfileStore(self.root / "phone", cost=QUICK)
        database, _code = store.create("Allo", PASSWORD)
        self.phone = End(store, store.profiles()[0].id, database, "Pixel")
        self.addCleanup(self.phone.close)
        self.computer = ProfileStore(self.root / "computer", cost=QUICK)
        self.done = threading.Event()
        self.received: list[tuple[str, str]] = []
        self.failures: list[str] = []
        self.receiver = ProfileReceiver(
            "Desk",
            self.computer.add_linked,
            host=LOCAL,
            on_received=self._received,
            on_failed=self._failed,
        )
        self.receiver.start()
        self.addCleanup(self.receiver.stop)

    def _received(self, bundle: LinkBundle, phone: str) -> None:
        self.received.append((bundle.name, phone))
        self.done.set()

    def _failed(self, reason: str) -> None:
        self.failures.append(reason)
        self.done.set()

    def bundle(self) -> LinkBundle:
        return self.phone.store.link_bundle(
            self.phone.profile_id, self.phone.database, sender_name="Pixel"
        )

    def give(self, code: str, bundle: LinkBundle | None = None) -> str:
        self.done.clear()
        hello = give_to(LOCAL, self.receiver.port, code, bundle or self.bundle(), "Pixel")
        self.assertTrue(self.done.wait(10), "the computer never finished")
        return hello.name

    def test_the_computer_takes_the_profile_and_it_syncs_after(self) -> None:
        self.phone.book.journal.add(TODAY, "made on the phone")
        bundle = self.bundle()
        self.assertEqual(self.give(self.receiver.offer().code, bundle), "Desk")
        self.assertEqual(self.received, [("Allo", "Pixel")])
        self.assertEqual(self.receiver.seconds_left, 0.0, "the code is used up")
        self.phone.replica.confirmed(bundle.device, "Desk", bundle.upto)  # as the phone does
        desk = End(
            self.computer,
            self.phone.profile_id,
            self.computer.unlock(self.phone.profile_id, PASSWORD),
            "Desk",
        )
        self.addCleanup(desk.close)
        self.assertEqual(content(desk.database), content(self.phone.database))
        self.assertEqual(desk.book.device, bundle.device)
        linked = desk.book.linked_devices()
        self.assertEqual([(p.device, p.name) for p in linked], [(self.phone.book.device, "Pixel")])
        self.assertEqual(linked[0].synced_to, bundle.upto, "the phone has it all")
        server = SyncServer(desk.replica, host=LOCAL, port=0)
        server.start()
        self.addCleanup(server.stop)
        result = sync_with(LOCAL, server.port, self.phone.replica)
        self.assertEqual(result.sent, 0, "the computer already had everything")
        self.assertEqual(result.received, 0, "and it sent none of it back")
        self.phone.book.journal.add(TODAY, "after giving")
        self.assertGreater(sync_with(LOCAL, server.port, self.phone.replica).sent, 0)
        self.assertEqual(content(desk.database), content(self.phone.database))

    def test_a_bundle_without_a_sender_or_with_a_bad_one_still_opens(self) -> None:
        plain = self.phone.store.link_bundle(self.phone.profile_id, self.phone.database)
        self.assertEqual((plain.sender, plain.sender_name), ("", ""))
        self.give(self.receiver.offer().code, plain)
        database = self.computer.unlock(self.phone.profile_id, PASSWORD)
        self.addCleanup(database.close)
        self.assertEqual(Book(database).linked_devices(), [])
        from numbergoup.profiles import _note_sender

        for bad in ("not json", '{"device": 1, "name": "x", "upto": ""}', '{"device": "short",'
                    ' "name": "x", "upto": ""}', "{}"):  # fmt: skip
            _note_sender(database, bad)
        self.assertEqual(Book(database).linked_devices(), [])
        roundtrip = LinkBundle.from_dict(self.bundle().as_dict())
        self.assertEqual(roundtrip.sender_name, "Pixel")
        with self.assertRaises(ProtocolError):
            LinkBundle.from_dict({**self.bundle().as_dict(), "sender": "nope"})

    def test_a_wrong_or_used_code_is_turned_away(self) -> None:
        offer = self.receiver.offer()
        with self.assertRaises(ProtocolError):
            give_to(LOCAL, self.receiver.port, new_code(), self.bundle(), "Guesser")
        with self.assertRaisesRegex(RefusedError, "expired"):
            give_to(LOCAL, self.receiver.port, offer.code, self.bundle(), "Pixel")
        self.assertEqual(EXPIRED.split(".")[0], "That code has expired")
        self.receiver.offer()
        self.receiver.cancel()
        self.assertEqual(self.receiver.seconds_left, 0.0)
        with self.assertRaises(RefusedError):
            give_to(LOCAL, self.receiver.port, offer.code, self.bundle(), "Pixel")
        self.assertEqual(self.received, [])

    def test_a_profile_already_here_is_refused_with_the_reason(self) -> None:
        self.give(self.receiver.offer().code)
        self.done.clear()
        with self.assertRaisesRegex(RefusedError, "already on this device"):
            give_to(LOCAL, self.receiver.port, self.receiver.offer().code, self.bundle(), "Pixel")
        self.assertTrue(self.done.wait(10))
        self.assertIn("already on this device", self.failures[-1])

    def test_only_giving_is_taken(self) -> None:
        self.receiver.offer()
        invite = Invite(LOCAL, self.receiver.port, self.phone.profile_id, new_code())
        with self.assertRaisesRegex(RefusedError, "Open the profile there first"):
            pair_with(invite, "Pixel")
        self.assertIn("waiting for a profile", NOT_GIVING)
        self.assertGreater(self.receiver.seconds_left, 0, "a wrong mode doesn't use the code")

    def test_a_bundle_for_another_profile_is_dropped(self) -> None:
        bundle = self.bundle()
        other = LinkBundle("f" * 16, bundle.name, bundle.keys_json, bundle.sealed)
        with mock.patch("numbergoup.sync.client.new_hello") as hello:
            from numbergoup.sync.handshake import new_hello

            hello.side_effect = lambda mode, _profile, device, name: new_hello(
                mode, bundle.profile_id, device, name
            )
            self.done.clear()
            with self.assertRaises(ProtocolError):
                give_to(LOCAL, self.receiver.port, self.receiver.offer().code, other, "Pixel")
        self.assertTrue(self.done.wait(10))
        self.assertIn("different profile", self.failures[-1])
        self.assertEqual(self.computer.profiles(), [])

    def test_the_phone_finds_a_computer_showing_a_code(self) -> None:
        showing = [False]
        responder = TakingResponder(
            "Desk", self.receiver.port, host=LOCAL, port=0, taking=lambda: showing[0]
        )
        responder.start()
        self.addCleanup(responder.stop)
        self.assertIsNone(find_taker(targets=(LOCAL,), port=responder.port, timeout=0.3))
        showing[0] = True
        found = find_taker(targets=(LOCAL,), port=responder.port, timeout=3)
        self.assertEqual(found, (LOCAL, self.receiver.port, "Desk"))

    def test_a_port_in_use_is_reported_and_stopping_twice_is_fine(self) -> None:
        busy = ProfileReceiver("Desk", self.computer.add_linked, host=LOCAL,
                               port=self.receiver.port)  # fmt: skip
        with self.assertRaises(OSError):
            busy.start()
        with self.assertRaises(RuntimeError):
            _ = busy.port
        idle = ProfileReceiver("Desk", lambda _bundle: None)
        idle.stop()  # never started: nothing to do

    def test_a_keep_that_fails_oddly_is_reported(self) -> None:
        def broken(_bundle: LinkBundle) -> None:
            raise UserError("Disk full.")

        receiver = ProfileReceiver("Desk", broken, host=LOCAL, on_failed=self._failed)
        receiver.start()
        self.addCleanup(receiver.stop)
        self.done.clear()
        with self.assertRaisesRegex(RefusedError, "Disk full"):
            give_to(LOCAL, receiver.port, receiver.offer().code, self.bundle(), "Pixel")
        self.assertTrue(self.done.wait(10))
        self.assertEqual(self.failures[-1], "Disk full.")


if __name__ == "__main__":
    unittest.main()
