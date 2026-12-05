"""A connection between two devices: JSON messages, framed, then sealed.

Each message is a 4-byte big-endian length and that many bytes. The hellos go
in the clear; after :meth:`Channel.secure` every message is sealed with
AES-256-GCM under the session key. Each seal is bound to who sent it and its
place in the conversation, so a message can't be replayed, reordered or
reflected back to its sender.
"""

from __future__ import annotations

import contextlib
import json
import socket
import struct
from typing import Any

from sealbox.seal import DecryptionError, seal, unseal

from numbergoup.sealing import FORMAT

MAX_MESSAGE = 128 * 1024 * 1024  # room for a whole database when pairing
_LENGTH = struct.Struct(">I")
ROLES = ("client", "server")


class ProtocolError(Exception):
    """The other end broke off, sent something unexpected, or doesn't hold the key."""


class Channel:
    """One end of a connection."""

    def __init__(self, sock: socket.socket, role: str, *, timeout: float = 30.0) -> None:
        """Talk over ``sock`` as ``role`` (``client`` or ``server``)."""
        if role not in ROLES:
            raise ValueError("A channel is a client or a server.")
        self._sock = sock
        self._sock.settimeout(timeout)
        self._role = role
        self._peer = ROLES[1 - ROLES.index(role)]
        self._key: bytes | None = None
        self._sent = 0
        self._received = 0

    # ----- framing -----

    def _write(self, data: bytes) -> None:
        if len(data) > MAX_MESSAGE:
            raise ProtocolError("That message is too big to send.")
        try:
            self._sock.sendall(_LENGTH.pack(len(data)) + data)
        except OSError as error:
            raise ProtocolError(f"The connection was lost: {error}") from error

    def _read_exactly(self, size: int) -> bytes:
        chunks = []
        while size:
            try:
                chunk = self._sock.recv(min(size, 1 << 20))
            except OSError as error:
                raise ProtocolError(f"The connection was lost: {error}") from error
            if not chunk:
                raise ProtocolError("The other device hung up.")
            chunks.append(chunk)
            size -= len(chunk)
        return b"".join(chunks)

    def _read(self) -> bytes:
        (size,) = _LENGTH.unpack(self._read_exactly(_LENGTH.size))
        if size > MAX_MESSAGE:
            raise ProtocolError("The other device sent too much.")
        return self._read_exactly(size)

    @staticmethod
    def _decode(data: bytes) -> dict[str, Any]:
        try:
            message = json.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as error:
            raise ProtocolError("The other device sent something unreadable.") from error
        if not isinstance(message, dict):
            raise ProtocolError("The other device sent something unreadable.")
        return message

    @staticmethod
    def _encode(message: dict[str, Any]) -> bytes:
        return json.dumps(message, separators=(",", ":")).encode("utf-8")

    # ----- messages -----

    def send_plain(self, message: dict[str, Any]) -> None:
        """Send a hello, before the channel is secured."""
        if self._key is not None:
            raise ProtocolError("The channel is already secured.")
        self._write(self._encode(message))

    def receive_plain(self) -> dict[str, Any]:
        """Receive a hello, before the channel is secured."""
        if self._key is not None:
            raise ProtocolError("The channel is already secured.")
        return self._decode(self._read())

    def secure(self, key: bytes) -> None:
        """Seal everything from now on with the session ``key``."""
        self._key = key

    def _context(self, sender: str, number: int) -> bytes:
        return f"numbergoup sync message {sender} {number}".encode("ascii")

    def send(self, message: dict[str, Any]) -> None:
        """Send a sealed message."""
        if self._key is None:
            raise ProtocolError("The channel isn't secured yet.")
        context = self._context(self._role, self._sent)
        self._write(seal(self._key, self._encode(message), context, FORMAT))
        self._sent += 1

    def receive(self) -> dict[str, Any]:
        """Receive a sealed message; raise :class:`ProtocolError` if it doesn't open."""
        if self._key is None:
            raise ProtocolError("The channel isn't secured yet.")
        blob = self._read()
        try:
            data = unseal(self._key, blob, self._context(self._peer, self._received), FORMAT)
        except DecryptionError as error:
            raise ProtocolError("The other device doesn't hold this profile's key.") from error
        self._received += 1
        return self._decode(data)

    def close(self) -> None:
        """Close the connection."""
        with contextlib.suppress(OSError):
            self._sock.shutdown(socket.SHUT_RDWR)
        self._sock.close()
