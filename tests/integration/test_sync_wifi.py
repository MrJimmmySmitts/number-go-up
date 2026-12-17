"""Tests for syncing over the network (``sync``): pairing, the handshake, syncing and finding.

Both ends run here: the desktop's server on its own thread, the phone on this one,
talking over localhost.
"""

from __future__ import annotations

import os
import socket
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

from checks import add_default_tasks
from sealbox.keys import ScryptCost

from numbergoup.domain.errors import UserError
from numbergoup.domain.notes import NoteColour
from numbergoup.domain.settings import CHARACTER_NAME
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.service.replica import BookReplica
from numbergoup.storage.database import Database
from numbergoup.sync.channel import Channel, ProtocolError
from numbergoup.sync.client import give_to, pair_with, sync_with
from numbergoup.sync.discovery import Responder, find
from numbergoup.sync.handshake import RefusedError
from numbergoup.sync.pairing import (
    Invite,
    LinkBundle,
    PairingOffer,
    format_code,
    new_code,
    normalise_code,
)
from numbergoup.sync.server import SyncServer

TODAY = date(2026, 12, 3)
PASSWORD = "correct horse battery"  # a test profile's password
QUICK = ScryptCost(n=2**10)
LOCAL = "127.0.0.1"
DISHES = "Do the dishes"


class Ticks:
    """A shared wall clock that moves on a millisecond every time it's read."""

    def __init__(self) -> None:
        self.millis = 1_800_000_000_000
        self._lock = threading.Lock()

    def __call__(self) -> int:
        with self._lock:
            self.millis += 1
            return self.millis


def content(database: Database) -> dict[str, object]:
    """Everything that syncs, by uid, without local ids or stamps."""
    connection = database.connection

    def rows(query: str) -> dict[str, tuple]:
        return {row[0]: tuple(row[1:]) for row in connection.execute(query)}

    return {
        "tasks": rows("SELECT uid, title, archived, starred FROM tasks"),
        "journal": rows("SELECT uid, entry_date, text FROM journal_entries"),
        "notes": rows("SELECT uid, title, body FROM notes"),
        "logs": rows(
            "SELECT l.uid, group_concat(a.skill || '=' || a.amount) FROM logs l"
            " LEFT JOIN awards a ON a.log_id = l.id GROUP BY l.id"
        ),
        "name": rows(f"SELECT key, value FROM settings WHERE key = '{CHARACTER_NAME}'"),
    }


class End:
    """One device: its profile store, open database, book and replica."""

    def __init__(self, store: ProfileStore, profile_id: str, database: Database, name: str):
        self.store = store
        self.profile_id = profile_id
        self.database = database
        self.book = Book(database, clock=lambda: TODAY)
        self.replica = BookReplica(self.book, profile_id, name)

    def close(self) -> None:
        self.book.close()


class WifiTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)  # last: after everything is closed
        self.root = Path(self._dir.name)
        patcher = mock.patch("numbergoup.domain.clock.wall_millis", Ticks())
        patcher.start()
        self.addCleanup(patcher.stop)
        store = ProfileStore(self.root / "desktop", cost=QUICK)
        database, _code = store.create("Allo", PASSWORD)
        profile_id = store.profiles()[0].id
        self.desktop = End(store, profile_id, database, "Desktop")
        add_default_tasks(self.desktop.book)
        self.addCleanup(self.desktop.close)
        self.synced = threading.Event()
        self.failures: list[str] = []
        self.paired: list[str] = []
        self.told_paired = threading.Event()
        self.server = SyncServer(
            self.desktop.replica,
            host=LOCAL,
            port=0,
            on_synced=lambda _result: self.synced.set(),
            on_paired=self.on_paired,
            on_failed=self.failed,
        )
        self.server.start()
        self.addCleanup(self.server.stop)

    def on_paired(self, name: str) -> None:
        self.paired.append(name)
        self.told_paired.set()

    def failed(self, reason: str) -> None:
        self.failures.append(reason)
        self.synced.set()

    # ----- helpers -----

    def offer(self) -> Invite:
        desktop = self.desktop
        offer = self.server.offer_pairing(
            lambda: desktop.store.link_bundle(desktop.profile_id, desktop.database)
        )
        return offer.invite(LOCAL, self.server.port)

    def pair_phone(self, folder: str = "phone") -> End:
        self.told_paired.clear()
        bundle = pair_with(self.offer(), "Pixel")
        # The server tells of a pairing after it sends the bundle, so it may come a moment later.
        self.assertTrue(self.told_paired.wait(10), "the desktop never told of the pairing")
        store = ProfileStore(self.root / folder, cost=QUICK)
        store.add_linked(bundle)
        phone = End(store, bundle.profile_id, store.unlock(bundle.profile_id, PASSWORD), "Pixel")
        self.addCleanup(phone.close)
        return phone

    def sync(self, phone: End) -> tuple[int, int]:
        """Sync ``phone`` with the desktop; return (sent, received) as the phone saw it."""
        self.synced.clear()
        result = sync_with(LOCAL, self.server.port, phone.replica)
        self.assertTrue(self.synced.wait(10), "the desktop never finished")
        self.assertEqual(self.failures, [])
        return result.sent, result.received

    # ----- pairing -----

    def test_pairing_copies_the_profile_with_its_own_device_id(self) -> None:
        self.desktop.book.journal.add(TODAY, "before pairing")
        phone = self.pair_phone()
        self.assertEqual(self.paired, ["Pixel"])
        self.assertEqual(content(phone.database), content(self.desktop.database))
        self.assertNotEqual(phone.book.device, self.desktop.book.device)
        self.assertEqual(phone.store.profiles()[0].name, "Allo")
        self.assertFalse(any(phone.store.folder.rglob("new-device")), "used up on first open")
        phone.close()
        again = phone.store.unlock(phone.profile_id, PASSWORD)
        self.assertEqual(again.clock.device, phone.book.device, "only changes once")
        again.close()
        with self.assertRaises(UserError):
            phone.store.unlock(phone.profile_id, "not the password")
        phone.book = Book(phone.store.unlock(phone.profile_id, PASSWORD), clock=lambda: TODAY)

    def test_the_first_sync_doesnt_resend_what_the_copy_has(self) -> None:
        self.desktop.book.journal.add(TODAY, "before pairing")
        phone = self.pair_phone()
        linked = {p.device: p for p in self.desktop.book.linked_devices()}
        self.assertIn(phone.book.device, linked, "the desktop knows the copy's id at once")
        self.assertEqual(linked[phone.book.device].name, "Pixel")
        self.assertEqual(self.sync(phone), (0, 0), "nothing new either way")
        self.desktop.book.journal.add(TODAY, "after pairing")
        sent, received = self.sync(phone)
        self.assertEqual(sent, 0)
        self.assertIn(received, (1, 2), "only the new line (and its journal score)")
        self.assertEqual(content(phone.database), content(self.desktop.database))

    def test_a_copy_from_an_older_desktop_makes_its_own_device_id(self) -> None:
        bundle = self.desktop.store.link_bundle(self.desktop.profile_id, self.desktop.database)
        old = LinkBundle(bundle.profile_id, bundle.name, bundle.keys_json, bundle.sealed)
        self.assertEqual(LinkBundle.from_dict(old.as_dict()), old)
        store = ProfileStore(self.root / "old", cost=QUICK)
        store.add_linked(old)
        database = store.unlock(old.profile_id, PASSWORD)
        self.addCleanup(database.close)
        self.assertNotIn(database.clock.device, ("", self.desktop.book.device, bundle.device))
        with self.assertRaises(ProtocolError):
            LinkBundle.from_dict({**bundle.as_dict(), "device": "not an id"})

    def test_a_code_works_once(self) -> None:
        invite = self.offer()
        pair_with(invite, "Pixel")
        with self.assertRaises(RefusedError):
            pair_with(invite, "Someone else")

    def test_a_wrong_code_fails_and_uses_the_code_up(self) -> None:
        invite = self.offer()
        wrong = Invite(invite.host, invite.port, invite.profile, new_code())
        with self.assertRaises(ProtocolError):
            pair_with(wrong, "Guesser")
        with self.assertRaises(RefusedError):
            pair_with(invite, "Pixel")
        self.assertEqual(self.paired, [])

    def test_codes_expire(self) -> None:
        now = [0.0]
        offer = PairingOffer("0" * 16, lambda: None, seconds=300, now=lambda: now[0])  # type: ignore[arg-type,return-value]
        now[0] = 299.0
        self.assertFalse(offer.expired)
        now[0] = 300.0
        self.assertTrue(offer.expired)
        self.assertFalse(offer.take())
        self.server.cancel_pairing()
        with self.assertRaises(RefusedError):
            pair_with(Invite(LOCAL, self.server.port, self.desktop.profile_id, new_code()), "x")

    def test_the_same_profile_cant_be_added_twice(self) -> None:
        bundle = pair_with(self.offer(), "Pixel")
        store = ProfileStore(self.root / "phone", cost=QUICK)
        store.add_linked(bundle)
        with self.assertRaises(UserError):
            store.add_linked(bundle)

    def test_invites_and_codes_read_back(self) -> None:
        invite = Invite("192.168.1.20", 47474, "0123456789abcdef", new_code())
        self.assertEqual(Invite.parse(invite.to_text()), invite)
        for bad in ("", "NGU1 host 0 0123456789abcdef ABCDEFGHJK", "NGU2 h 1 0123456789abcdef x"):
            with self.assertRaises(ValueError):
                Invite.parse(bad)
        code = new_code()
        self.assertEqual(normalise_code(format_code(code).lower()), code)
        with self.assertRaises(ValueError):
            normalise_code("OOOOO-11111")

    # ----- syncing -----

    def test_changes_go_both_ways_and_then_nothing_is_resent(self) -> None:
        phone = self.pair_phone()
        phone.book.journal.add(TODAY, "on the phone")
        phone.book.tasks.log(phone.book.tasks.find(DISHES)[0].task.id)
        self.desktop.book.notes.save(None, "Shopping", ["eggs"], NoteColour.GREEN)
        self.desktop.book.set_setting(CHARACTER_NAME, "Allo Bear")
        sent, received = self.sync(phone)
        self.assertGreater(sent, 0)
        self.assertGreater(received, 0)
        self.sync(phone)  # carries the desktop's re-scored journal back
        self.assertEqual(content(phone.database), content(self.desktop.database))
        self.assertEqual(phone.book.setting(CHARACTER_NAME, None), "Allo Bear")
        self.assertEqual(self.sync(phone), (0, 0), "nothing new either way")
        self.assertEqual([p.name for p in self.desktop.book.linked_devices()], ["Pixel"])
        self.assertEqual([p.name for p in phone.book.linked_devices()], ["Desktop"])

    def test_a_sync_cut_off_part_way_just_runs_again(self) -> None:
        phone = self.pair_phone()
        phone.book.journal.add(TODAY, "from the phone")
        self.desktop.book.journal.add(TODAY, "from the desktop")
        broken = mock.patch.object(phone.replica, "incoming", side_effect=ProtocolError("cut"))
        with broken, self.assertRaises(ProtocolError):
            sync_with(LOCAL, self.server.port, phone.replica)
        self.assertTrue(self.synced.wait(10))
        self.failures.clear()
        self.sync(phone)
        self.sync(phone)
        self.assertEqual(content(phone.database), content(self.desktop.database))
        self.assertEqual(len(phone.book.journal.entries_on(TODAY)), 2)

    def test_a_device_without_the_key_is_turned_away(self) -> None:
        phone = self.pair_phone()
        linked = self.desktop.book.linked_devices()  # from pairing
        wrong_key = mock.patch.object(phone.replica, "derive_key", return_value=b"x" * 32)
        with wrong_key, self.assertRaises(ProtocolError):
            sync_with(LOCAL, self.server.port, phone.replica)
        self.assertTrue(self.synced.wait(10))
        self.assertEqual(len(self.failures), 1)
        self.assertEqual(self.desktop.book.linked_devices(), linked, "no sync recorded")

    def test_other_profiles_and_unpaired_copies_are_refused(self) -> None:
        phone = self.pair_phone()
        desktop_device = self.desktop.book.device

        class OtherProfile(BookReplica):
            @property
            def profile_id(self) -> str:
                return "f" * 16

        class SameDevice(BookReplica):
            @property
            def device(self) -> str:
                return desktop_device

        for kind in (OtherProfile, SameDevice):
            with self.assertRaises(RefusedError, msg=kind.__name__):
                sync_with(LOCAL, self.server.port, kind(phone.book, phone.profile_id, "Pixel"))

    def test_giving_a_profile_to_the_sync_port_is_refused_with_a_reason(self) -> None:
        """Only "Add a profile from a phone" takes a profile; the sync port says so."""
        bundle = self.desktop.store.link_bundle(self.desktop.profile_id, self.desktop.database)
        code = format_code(new_code())
        with self.assertRaisesRegex(RefusedError, "Add a profile from a phone"):
            give_to(LOCAL, self.server.port, code, bundle, "Pixel")
        self.assertEqual(self.desktop.book.linked_devices(), [], "nothing linked")

    def test_an_unlinked_phone_is_turned_away_until_paired_again(self) -> None:
        phone = self.pair_phone()
        self.sync(phone)
        self.desktop.book.unlink(phone.book.device)
        self.assertEqual(self.desktop.book.linked_devices(), [])
        with self.assertRaisesRegex(RefusedError, "unlinked"):
            sync_with(LOCAL, self.server.port, phone.replica)
        again = self.pair_phone("phone again")  # a fresh copy has a new device id
        self.sync(again)
        self.assertEqual([p.name for p in self.desktop.book.linked_devices()], ["Pixel"])

    def test_an_unreachable_computer_is_reported(self) -> None:
        phone = self.pair_phone()
        spare = socket.socket()
        spare.bind((LOCAL, 0))
        port = spare.getsockname()[1]
        spare.close()
        with self.assertRaises(ProtocolError):
            sync_with(LOCAL, port, phone.replica)

    def test_only_new_changes_are_sent(self) -> None:
        phone = self.pair_phone()
        self.sync(phone)
        phone.book.notes.save(None, "One", ["x"], NoteColour.PINK)
        with mock.patch.object(
            self.desktop.replica, "incoming", wraps=self.desktop.replica.incoming
        ) as incoming:
            self.assertEqual(self.sync(phone), (1, 0))
        self.assertEqual([change.kind for change in incoming.call_args.args[0]], ["note"])

    # ----- finding the desktop -----

    def test_the_phone_finds_the_desktop(self) -> None:
        responder = Responder(self.desktop.profile_id, self.server.port, host=LOCAL, port=0)
        responder.start()
        self.addCleanup(responder.stop)
        found = find(self.desktop.profile_id, targets=(LOCAL,), port=responder.port, timeout=3)
        self.assertEqual(found, (LOCAL, self.server.port))
        missing = find("f" * 16, targets=(LOCAL,), port=responder.port, timeout=0.3)
        self.assertIsNone(missing)

    # ----- the channel -----

    def test_sealed_messages_cant_be_tampered_with_or_reflected(self) -> None:
        left, right = socket.socketpair()
        client, server = Channel(left, "client"), Channel(right, "server")
        self.addCleanup(client.close)
        self.addCleanup(server.close)
        for end in (client, server):
            end.secure(b"k" * 32)
        client.send({"n": 1})
        self.assertEqual(server.receive(), {"n": 1})
        client.send({"n": 2})
        data = bytearray(right.recv(1 << 16))
        data[-1] ^= 1
        left.sendall(bytes(data))  # tampered, and now coming from the wrong side
        with self.assertRaises(ProtocolError):
            server.receive()


if __name__ == "__main__":
    unittest.main()
