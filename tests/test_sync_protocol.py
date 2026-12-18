"""Tests for the sync protocol's edges: framing, sealing, hellos, handshakes and discovery.

Each end of a :class:`~numbergoup.sync.channel.Channel` is one side of a local socket pair.
"""

from __future__ import annotations

import base64
import socket
import sys
import threading
import unittest
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.sync import channel as channel_module
from numbergoup.sync import discovery
from numbergoup.sync.channel import Channel, ProtocolError
from numbergoup.sync.discovery import Responder, find, find_pairing, local_address
from numbergoup.sync.handshake import (
    MAX_NAME_LENGTH,
    NONCE_SIZE,
    PROTOCOL_VERSION,
    Hello,
    RefusedError,
    client_handshake,
    new_hello,
    receive_hello,
    refuse,
    server_handshake,
)
from numbergoup.sync.pairing import OneTimeCode

PROFILE = "0123456789abcdef"
DEVICE = "fedcba9876543210"
LOCAL = "127.0.0.1"
KEY = bytes(32)


def same_key(_salt: bytes, _info: bytes) -> bytes:
    return KEY


def other_key(_salt: bytes, _info: bytes) -> bytes:
    return b"\x01" * 32


class Pair:
    """Two channels joined by a socket pair; closed at the end of the test."""

    def __init__(self, test: unittest.TestCase) -> None:
        left, right = socket.socketpair()
        test.addCleanup(left.close)
        test.addCleanup(right.close)
        self.left, self.right = left, right
        self.client = Channel(left, "client", timeout=5)
        self.server = Channel(right, "server", timeout=5)


def in_thread(work: Callable[[], Any]) -> dict[str, Any]:
    """Run ``work`` on a thread; the returned dict gets its ``result`` or ``error``."""
    outcome: dict[str, Any] = {}

    def run() -> None:
        try:
            outcome["result"] = work()
        except Exception as error:  # noqa: BLE001 - handed back to the test to check
            outcome["error"] = error

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    outcome["thread"] = thread
    return outcome


class ChannelTests(unittest.TestCase):
    def test_only_clients_and_servers(self) -> None:
        with socket.socket() as sock, self.assertRaises(ValueError):
            Channel(sock, "spectator")

    def test_plain_then_sealed_messages(self) -> None:
        pair = Pair(self)
        pair.client.send_plain({"hi": 1})
        self.assertEqual(pair.server.receive_plain(), {"hi": 1})
        with self.assertRaises(ProtocolError):
            pair.client.send({"too": "soon"})
        with self.assertRaises(ProtocolError):
            pair.server.receive()
        pair.client.secure(KEY)
        pair.server.secure(KEY)
        with self.assertRaises(ProtocolError):
            pair.client.send_plain({"too": "late"})
        with self.assertRaises(ProtocolError):
            pair.server.receive_plain()
        pair.client.send({"sealed": True})
        self.assertEqual(pair.server.receive(), {"sealed": True})

    def test_a_reflected_message_doesnt_open(self) -> None:
        pair = Pair(self)
        pair.client.secure(KEY)
        pair.server.secure(KEY)
        pair.client.send({"n": 1})
        blob = pair.server._read()  # the raw sealed bytes, sent straight back
        pair.right.sendall(channel_module._LENGTH.pack(len(blob)) + blob)
        with self.assertRaisesRegex(ProtocolError, "key"):
            pair.client.receive()

    def test_unreadable_and_oversized_messages(self) -> None:
        pair = Pair(self)
        for junk in (b"\xff\xfe", b"not json", b"[1, 2]"):
            pair.left.sendall(channel_module._LENGTH.pack(len(junk)) + junk)
            with self.assertRaisesRegex(ProtocolError, "unreadable"):
                pair.server.receive_plain()
        pair.left.sendall(channel_module._LENGTH.pack(channel_module.MAX_MESSAGE + 1))
        with self.assertRaisesRegex(ProtocolError, "too much"):
            pair.server.receive_plain()
        with (
            mock.patch.object(channel_module, "MAX_MESSAGE", 4),
            self.assertRaisesRegex(ProtocolError, "too big"),
        ):
            pair.client.send_plain({"long": "message"})

    def test_a_hangup_or_a_broken_connection(self) -> None:
        pair = Pair(self)
        pair.left.close()
        with self.assertRaisesRegex(ProtocolError, "hung up"):
            pair.server.receive_plain()
        broken = mock.Mock(spec=socket.socket)
        broken.recv.side_effect = ConnectionResetError("reset")
        broken.sendall.side_effect = ConnectionResetError("reset")
        channel = Channel(broken, "client")
        with self.assertRaisesRegex(ProtocolError, "lost"):
            channel.receive_plain()
        with self.assertRaisesRegex(ProtocolError, "lost"):
            channel.send_plain({})


class HelloTests(unittest.TestCase):
    def good(self, **changes: Any) -> dict[str, Any]:
        raw = new_hello("sync", PROFILE, DEVICE, "Jim's phone").as_dict()
        raw.update(changes)
        return raw

    def test_reads_back(self) -> None:
        hello = Hello.from_dict(self.good())
        self.assertEqual((hello.mode, hello.profile, hello.device), ("sync", PROFILE, DEVICE))
        self.assertEqual(Hello.from_dict(self.good(device="")).device, "", "a phone pairing")

    def test_names_are_cut_short(self) -> None:
        self.assertEqual(len(new_hello("sync", PROFILE, DEVICE, "x" * 500).name), MAX_NAME_LENGTH)

    def test_bad_hellos(self) -> None:
        short_nonce = base64.b64encode(bytes(NONCE_SIZE - 1)).decode()
        for changes in (
            {"ngu": PROTOCOL_VERSION + 1},
            {"nonce": "not base64!"},
            {"nonce": 5},
            {"nonce": short_nonce},
            {"mode": "dance"},
            {"profile": "short"},
            {"profile": None},
            {"device": "nope"},
            {"device": 7},
            {"name": None},
            {"name": "x" * 500},
        ):
            with self.subTest(changes), self.assertRaises(ProtocolError):
                Hello.from_dict(self.good(**changes))

    def test_a_refusal_carries_its_reason(self) -> None:
        with self.assertRaisesRegex(RefusedError, "unlinked"):
            Hello.from_dict({"ngu": PROTOCOL_VERSION, "error": "This phone was unlinked."})


class HandshakeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.pair = Pair(self)
        self.hello = new_hello("sync", PROFILE, DEVICE, "phone")

    def server_side(self, answer: Hello, source: Callable[[bytes, bytes], bytes]) -> dict:
        def work() -> None:
            client = receive_hello(self.pair.server)
            server_handshake(self.pair.server, client, answer, source)

        return in_thread(work)

    def test_matching_keys_shake_hands(self) -> None:
        answer = new_hello("sync", PROFILE, "", "desktop")
        server = self.server_side(answer, same_key)
        self.assertEqual(client_handshake(self.pair.client, self.hello, same_key), answer)
        server["thread"].join(5)
        self.assertNotIn("error", server)

    def test_an_answer_about_another_profile(self) -> None:
        answer = new_hello("sync", "1" * 16, "", "desktop")
        self.server_side(answer, same_key)
        with self.assertRaisesRegex(ProtocolError, "something else"):
            client_handshake(self.pair.client, self.hello, same_key)

    def test_different_keys_fail_on_both_sides(self) -> None:
        server = self.server_side(new_hello("sync", PROFILE, "", "desktop"), other_key)
        with self.assertRaises(ProtocolError):
            client_handshake(self.pair.client, self.hello, same_key)
        server["thread"].join(5)
        self.assertIsInstance(server.get("error"), ProtocolError)

    def test_a_wrong_sealed_hello_from_the_server(self) -> None:
        def work() -> None:
            receive_hello(self.pair.server)
            self.pair.server.send_plain(new_hello("sync", PROFILE, "", "desktop").as_dict())
            self.pair.server.secure(KEY)
            self.pair.server.receive()
            self.pair.server.send({"hello": "someone else"})

        in_thread(work)
        with self.assertRaisesRegex(ProtocolError, "bad hello"):
            client_handshake(self.pair.client, self.hello, same_key)

    def test_a_wrong_sealed_hello_from_the_client(self) -> None:
        def work() -> None:
            self.pair.client.send_plain(self.hello.as_dict())
            self.pair.client.receive_plain()
            self.pair.client.secure(KEY)
            self.pair.client.send({"hello": "someone else"})

        in_thread(work)
        client = receive_hello(self.pair.server)
        with self.assertRaisesRegex(ProtocolError, "bad hello"):
            server_handshake(
                self.pair.server, client, new_hello("sync", PROFILE, "", "d"), same_key
            )

    def test_refusing_tells_the_client_why(self) -> None:
        def work() -> None:
            receive_hello(self.pair.server)
            refuse(self.pair.server, "Not this profile.")

        in_thread(work)
        with self.assertRaisesRegex(RefusedError, "Not this profile"):
            client_handshake(self.pair.client, self.hello, same_key)


class DiscoveryTests(unittest.TestCase):
    def responder(self, *, pairing: bool = False) -> Responder:
        responder = Responder(PROFILE, 4321, host=LOCAL, port=0, pairing=lambda: pairing)
        responder.start()
        self.addCleanup(responder.stop)
        return responder

    def test_finds_the_computer_and_ignores_strangers(self) -> None:
        responder = self.responder()
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as stranger:
            for junk in (b"\xff", b"[]", b'{"ngu": 99}', b'{"ngu": 1, "find": "nobody"}'):
                stranger.sendto(junk, (LOCAL, responder.port))
        found = find(PROFILE, targets=(LOCAL,), port=responder.port, timeout=3)
        self.assertEqual(found, (LOCAL, 4321))

    def test_answers_for_pairing_only_while_a_code_shows(self) -> None:
        quiet = self.responder(pairing=False)
        self.assertIsNone(find_pairing(targets=(LOCAL,), port=quiet.port, timeout=0.3))
        showing = self.responder(pairing=True)
        found = find_pairing(targets=(LOCAL,), port=showing.port, timeout=3)
        self.assertEqual(found, (LOCAL, 4321, PROFILE))

    def test_answers_that_dont_fit_are_skipped(self) -> None:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as fake:
            fake.bind((LOCAL, 0))
            fake.settimeout(3)
            port = fake.getsockname()[1]

            def answer_badly() -> None:
                _question, sender = fake.recvfrom(1024)
                fake.sendto(discovery._packet(profile="1" * 16, port=1), sender)
                fake.sendto(discovery._packet(pairing="bad id", port=1), sender)
                fake.sendto(discovery._packet(profile=PROFILE, port="1"), sender)

            in_thread(answer_badly)
            self.assertIsNone(find(PROFILE, targets=(LOCAL,), port=port, timeout=0.5))
            in_thread(answer_badly)
            self.assertIsNone(find_pairing(targets=(LOCAL,), port=port, timeout=0.5))

    def test_not_a_profile_id(self) -> None:
        with self.assertRaises(ValueError):
            find("not an id")

    def test_a_responder_that_isnt_running_has_no_port(self) -> None:
        responder = Responder(PROFILE, 4321, host=LOCAL, port=0)
        with self.assertRaises(RuntimeError):
            _ = responder.port
        responder.stop()  # stopping one that never started is fine

    def test_a_port_in_use_is_reported(self) -> None:
        busy = self.responder()
        with mock.patch.object(discovery.socket.socket, "bind", side_effect=OSError("in use")):
            clash = Responder(PROFILE, 4321, host=LOCAL, port=busy.port)
            with self.assertRaises(OSError):
                clash.start()

    def test_local_address(self) -> None:
        self.assertRegex(local_address(), r"^\d+\.\d+\.\d+\.\d+$")
        with mock.patch.object(discovery.socket.socket, "connect", side_effect=OSError("no net")):
            self.assertEqual(local_address(), "127.0.0.1")


class OneTimeCodeTests(unittest.TestCase):
    """A code shown for pairing works once, and only until it runs out."""

    def setUp(self) -> None:
        self.time = 100.0

    def now(self) -> float:
        return self.time

    def test_a_code_works_once(self) -> None:
        code = OneTimeCode(seconds=60, now=self.now)
        self.assertTrue(code.take())
        self.assertFalse(code.take(), "a used code is turned away")
        self.assertTrue(code.expired)
        self.assertEqual(code.seconds_left, 0.0)

    def test_a_code_runs_out_on_time(self) -> None:
        code = OneTimeCode(seconds=60, now=self.now)
        self.time += 20
        self.assertEqual(code.seconds_left, 40.0)
        self.assertFalse(code.expired)
        self.time += 40
        self.assertTrue(code.expired, "it runs out at its last second")
        self.assertEqual(code.seconds_left, 0.0)
        self.time += 5
        self.assertEqual(code.seconds_left, 0.0, "never below nothing")
        self.assertFalse(code.take(), "an expired code is turned away")


if __name__ == "__main__":
    unittest.main()
