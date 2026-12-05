"""The phone's side: pair with the desktop (or give it the phone's profile), then sync."""

from __future__ import annotations

import socket

from numbergoup.sync.channel import Channel, ProtocolError
from numbergoup.sync.handshake import GIVE, PAIR, SYNC, Hello, client_handshake, new_hello
from numbergoup.sync.pairing import (
    Invite,
    LinkBundle,
    pairing_key,
    receive_bundle,
    send_bundle,
)
from numbergoup.sync.session import Replica, SyncResult, client_session

CONNECT_SECONDS = 5.0


class UnreachableError(ProtocolError):
    """Nothing answered at the computer's address (closed, asleep, or another network)."""

    def __init__(self, host: str, reason: OSError) -> None:
        """Say that ``host`` couldn't be reached, and why."""
        super().__init__(f"Couldn't reach the computer at {host}: {reason}")
        self.host = host


def _connect(host: str, port: int, timeout: float) -> Channel:
    try:
        sock = socket.create_connection((host, port), timeout=CONNECT_SECONDS)
    except OSError as error:
        raise UnreachableError(host, error) from error
    return Channel(sock, "client", timeout=timeout)


def pair_with(invite: Invite, name: str, *, timeout: float = 60.0) -> LinkBundle:
    """Fetch a copy of the invite's profile; ``name`` is this device's, shown on the desktop."""
    channel = _connect(invite.host, invite.port, timeout)
    try:
        hello = new_hello(PAIR, invite.profile, "", name)
        client_handshake(channel, hello, pairing_key(invite.code))
        bundle = receive_bundle(channel)
    finally:
        channel.close()
    if bundle.profile_id != invite.profile:
        raise ProtocolError("The computer sent a different profile.")
    return bundle


def give_to(
    host: str, port: int, code: str, bundle: LinkBundle, name: str, *, timeout: float = 60.0
) -> Hello:
    """Give the computer at ``host``:``port`` (showing ``code``) a copy of a profile.

    ``name`` is this device's, shown on the computer. Returns the computer's
    hello (its name). :class:`~numbergoup.sync.handshake.RefusedError` if it turned the copy away.
    """
    channel = _connect(host, port, timeout)
    try:
        hello = new_hello(GIVE, bundle.profile_id, "", name)
        server = client_handshake(channel, hello, pairing_key(code))
        send_bundle(channel, bundle)
    finally:
        channel.close()
    return server


def sync_with(host: str, port: int, replica: Replica, *, timeout: float = 30.0) -> SyncResult:
    """Sync ``replica`` with the desktop at ``host``:``port``."""
    channel = _connect(host, port, timeout)
    try:
        hello = new_hello(SYNC, replica.profile_id, replica.device, replica.name)
        server = client_handshake(channel, hello, replica.derive_key)
        return client_session(channel, replica, server)
    finally:
        channel.close()
