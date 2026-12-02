"""A sync conversation, after the handshake: each side sends what's new, both ways.

1. The client sends its changes the server hasn't had.
2. The server merges them, confirms, and sends its own changes back.
3. The client merges those and confirms.

Each side records how far the other has got only once it's confirmed, so a
conversation cut off part way just sends the same changes again next time
(merging them twice does no harm).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from numbergoup.sync.changes import Change
from numbergoup.sync.channel import Channel, ProtocolError
from numbergoup.sync.handshake import Hello
from numbergoup.sync.merge import MergeResult


class Replica(Protocol):
    """One device's copy of a profile, as a sync conversation sees it."""

    @property
    def profile_id(self) -> str: ...

    @property
    def device(self) -> str: ...

    @property
    def name(self) -> str: ...

    def derive_key(self, salt: bytes, info: bytes) -> bytes:
        """Return a key derived from the profile's data key."""
        ...

    def welcome(self, peer: str) -> bool:
        """Return whether ``peer`` may sync (it hasn't been unlinked)."""
        ...

    def outgoing(self, peer: str) -> tuple[list[Change], str]:
        """Return the changes ``peer`` hasn't had, and the newest stamp looked at."""
        ...

    def incoming(self, changes: list[Change], peer: str) -> MergeResult:
        """Merge ``changes`` from ``peer``."""
        ...

    def confirmed(self, peer: str, name: str, upto: str) -> None:
        """Note that ``peer`` (called ``name``) has merged our changes up to ``upto``."""
        ...


@dataclass(frozen=True)
class SyncResult:
    """How a sync went."""

    peer: str
    peer_name: str
    sent: int
    received: int  # changes applied here
    rejected: int


def _batch(changes: list[Change], upto: str) -> dict[str, Any]:
    return {"changes": [change.as_dict() for change in changes], "upto": upto}


def _read_batch(message: dict[str, Any]) -> tuple[list[Change], str]:
    raw, upto = message.get("changes"), message.get("upto")
    if not isinstance(raw, list) or not isinstance(upto, str):
        raise ProtocolError("The other device sent a bad batch of changes.")
    try:
        return [Change.from_dict(item) for item in raw], upto
    except ValueError as error:
        raise ProtocolError("The other device sent a bad batch of changes.") from error


def _check_merged(message: dict[str, Any], upto: str) -> None:
    if message.get("merged") != upto:
        raise ProtocolError("The other device didn't confirm the changes.")


def client_session(channel: Channel, replica: Replica, server: Hello) -> SyncResult:
    """Sync with the server that sent ``server`` (the handshake is done)."""
    mine, my_upto = replica.outgoing(server.device)
    channel.send(_batch(mine, my_upto))
    reply = channel.receive()
    _check_merged(reply, my_upto)
    theirs, their_upto = _read_batch(reply)
    merged = replica.incoming(theirs, server.device)
    if my_upto:
        replica.confirmed(server.device, server.name, my_upto)
    channel.send({"merged": their_upto})
    return SyncResult(server.device, server.name, len(mine), merged.applied, merged.rejected)


def server_session(channel: Channel, replica: Replica, client: Hello) -> SyncResult:
    """Sync with the client that sent ``client`` (the handshake is done)."""
    theirs, their_upto = _read_batch(channel.receive())
    merged = replica.incoming(theirs, client.device)
    mine, my_upto = replica.outgoing(client.device)
    channel.send({"merged": their_upto, **_batch(mine, my_upto)})
    _check_merged(channel.receive(), my_upto)
    if my_upto:
        replica.confirmed(client.device, client.name, my_upto)
    return SyncResult(client.device, client.name, len(mine), merged.applied, merged.rejected)
