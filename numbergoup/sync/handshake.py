"""The handshake: two hellos in the clear, then each side proves it holds the key.

1. The client sends its hello: the mode (``sync``; ``pair`` to take a copy of the
   profile; ``give`` to hand a copy of its own over), the profile id, its device id
   and name, and a random nonce.
2. The server answers with its own device id, name and nonce, or refuses.
3. Both derive the session key from a shared secret (the profile's data key
   when syncing, the one-time code when pairing or giving), both nonces and both hellos.
4. Each sends a sealed "hello". It only opens under the same key, so a device
   without the secret is caught here. The secret itself never crosses the wire.
"""

from __future__ import annotations

import base64
import binascii
import re
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from numbergoup.sync.channel import Channel, ProtocolError

PROTOCOL_VERSION = 9  # 2: ledger; 3: events; 4: budget; 5: day notes; 6: goals; 7: quests;
#                     8: usage counts; 9: secrets
SYNC = "sync"
PAIR = "pair"  # the phone takes a copy of the computer's profile
GIVE = "give"  # the phone gives the computer a copy of its own profile
MODES = (SYNC, PAIR, GIVE)
NONCE_SIZE = 16
MAX_NAME_LENGTH = 60
_ID = re.compile(r"[0-9a-f]{16}")

# (salt, info) -> the session key. Salt is both nonces; info names the conversation.
KeySource = Callable[[bytes, bytes], bytes]


class RefusedError(ProtocolError):
    """The server said no, with a reason fit to show."""


@dataclass(frozen=True)
class Hello:
    """One side's opening message."""

    mode: str
    profile: str
    device: str  # '' for a phone that's pairing (it has no copy yet) and a computer taking one
    name: str
    nonce: bytes

    def as_dict(self) -> dict[str, Any]:
        """Return the hello as JSON-ready data."""
        return {
            "ngu": PROTOCOL_VERSION,
            "mode": self.mode,
            "profile": self.profile,
            "device": self.device,
            "name": self.name,
            "nonce": base64.b64encode(self.nonce).decode("ascii"),
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> Hello:
        """Read a hello; raise :class:`ProtocolError` (or :class:`RefusedError`) if it isn't."""
        if raw.get("ngu") != PROTOCOL_VERSION:
            raise ProtocolError("The other device runs a different version of the app.")
        if isinstance(raw.get("error"), str):
            raise RefusedError(raw["error"])
        try:
            nonce = base64.b64decode(raw.get("nonce", ""), validate=True)
        except (binascii.Error, TypeError, ValueError) as error:
            raise ProtocolError("The other device sent a bad hello.") from error
        mode, profile, device, name = (raw.get(k) for k in ("mode", "profile", "device", "name"))
        if (
            mode not in MODES
            or not isinstance(profile, str)
            or not _ID.fullmatch(profile)
            or not isinstance(device, str)
            or not (device == "" or _ID.fullmatch(device))
            or not isinstance(name, str)
            or len(name) > MAX_NAME_LENGTH
            or len(nonce) != NONCE_SIZE
        ):
            raise ProtocolError("The other device sent a bad hello.")
        return cls(mode, profile, device, name, nonce)


def new_hello(mode: str, profile: str, device: str, name: str) -> Hello:
    """Return this side's hello, with a fresh nonce."""
    return Hello(mode, profile, device, name[:MAX_NAME_LENGTH], secrets.token_bytes(NONCE_SIZE))


def _key(source: KeySource, client: Hello, server: Hello) -> bytes:
    info = "|".join(
        ["numbergoup session v1", client.mode, client.profile, client.device, server.device]
    ).encode("ascii")
    return source(client.nonce + server.nonce, info)


def client_handshake(channel: Channel, hello: Hello, source: KeySource) -> Hello:
    """Open a conversation from the client side; return the server's hello."""
    channel.send_plain(hello.as_dict())
    server = Hello.from_dict(channel.receive_plain())
    if server.mode != hello.mode or server.profile != hello.profile:
        raise ProtocolError("The other device answered about something else.")
    channel.secure(_key(source, hello, server))
    channel.send({"hello": "client"})
    if channel.receive() != {"hello": "server"}:
        raise ProtocolError("The other device sent a bad hello.")
    return server


def receive_hello(channel: Channel) -> Hello:
    """Read the client's hello (the server then answers or refuses)."""
    return Hello.from_dict(channel.receive_plain())


def refuse(channel: Channel, reason: str) -> None:
    """Turn the client away, telling it why."""
    channel.send_plain({"ngu": PROTOCOL_VERSION, "error": reason})


def server_handshake(channel: Channel, client: Hello, hello: Hello, source: KeySource) -> None:
    """Answer ``client`` with ``hello`` and check it holds the key."""
    channel.send_plain(hello.as_dict())
    channel.secure(_key(source, client, hello))
    if channel.receive() != {"hello": "client"}:
        raise ProtocolError("The other device sent a bad hello.")
    channel.send({"hello": "server"})
