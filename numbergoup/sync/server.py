"""The desktop's side: listen for linked phones (to sync) and new ones (to pair).

The server runs on its own thread and handles one connection at a time.
Database work goes through ``run``, so the app can do it on the thread that
owns the profile (the Qt UI passes a function that does); the default runs it
straight away.
"""

from __future__ import annotations

import socket
import threading
from collections.abc import Callable
from typing import Any, TypeVar

from numbergoup.sync.changes import Change
from numbergoup.sync.channel import Channel, ProtocolError
from numbergoup.sync.handshake import (
    PAIR,
    SYNC,
    new_hello,
    receive_hello,
    refuse,
    server_handshake,
)
from numbergoup.sync.merge import MergeResult
from numbergoup.sync.pairing import LinkBundle, PairingOffer, pairing_key, send_bundle
from numbergoup.sync.session import Replica, SyncResult, server_session

DEFAULT_PORT = 47474
_T = TypeVar("_T")
Runner = Callable[[Callable[[], Any]], Any]


def run_here(work: Callable[[], _T]) -> _T:
    """Run ``work`` on the calling thread (the default runner)."""
    return work()


class _Marshalled:
    """A replica whose database work goes through a runner."""

    def __init__(self, replica: Replica, run: Runner) -> None:
        self._replica = replica
        self._run = run

    @property
    def profile_id(self) -> str:
        return self._replica.profile_id

    @property
    def device(self) -> str:
        return self._replica.device

    @property
    def name(self) -> str:
        return self._replica.name

    def derive_key(self, salt: bytes, info: bytes) -> bytes:
        return self._run(lambda: self._replica.derive_key(salt, info))

    def welcome(self, peer: str) -> bool:
        return bool(self._run(lambda: self._replica.welcome(peer)))

    def outgoing(self, peer: str) -> tuple[list[Change], str]:
        return self._run(lambda: self._replica.outgoing(peer))

    def incoming(self, changes: list[Change], peer: str) -> MergeResult:
        return self._run(lambda: self._replica.incoming(changes, peer))

    def confirmed(self, peer: str, name: str, upto: str) -> None:
        self._run(lambda: self._replica.confirmed(peer, name, upto))


class SyncServer:
    """Listens on a TCP port while the profile is open."""

    def __init__(
        self,
        replica: Replica,
        *,
        host: str = "",
        port: int = DEFAULT_PORT,
        run: Runner = run_here,
        on_synced: Callable[[SyncResult], None] | None = None,
        on_paired: Callable[[str], None] | None = None,
        on_failed: Callable[[str], None] | None = None,
    ) -> None:
        """Serve ``replica`` on ``host``:``port`` (``port`` 0 picks a free one).

        ``on_synced`` gets each finished sync, ``on_paired`` the name of each
        newly paired phone, and ``on_failed`` the reason a connection failed.
        They're called on the server's thread.
        """
        self._replica = _Marshalled(replica, run)
        self._run = run
        self._address = (host, port)
        self._on_synced = on_synced
        self._on_paired = on_paired
        self._on_failed = on_failed
        self._offer: PairingOffer | None = None
        self._lock = threading.Lock()
        self._sock: socket.socket | None = None
        self._thread: threading.Thread | None = None
        self._stopping = threading.Event()

    @property
    def port(self) -> int:
        """Return the port it's listening on."""
        if self._sock is None:
            raise RuntimeError("The server isn't running.")
        return int(self._sock.getsockname()[1])

    def start(self) -> None:
        """Start listening (``OSError`` if the port can't be used)."""
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            sock.bind(self._address)
            sock.listen(4)
            sock.settimeout(0.25)
        except OSError:
            sock.close()
            raise
        self._sock = sock
        self._thread = threading.Thread(target=self._serve, name="numbergoup-sync", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Stop listening and wait for the thread to finish."""
        self._stopping.set()
        if self._thread is not None:
            self._thread.join(timeout=35)
        if self._sock is not None:
            self._sock.close()

    def offer_pairing(self, bundle: Callable[[], LinkBundle]) -> PairingOffer:
        """Start accepting a new phone with a fresh code (any earlier code stops working)."""
        offer = PairingOffer(self._replica.profile_id, bundle)
        with self._lock:
            self._offer = offer
        return offer

    def cancel_pairing(self) -> None:
        """Stop accepting new phones."""
        with self._lock:
            self._offer = None

    def _serve(self) -> None:
        assert self._sock is not None
        while not self._stopping.is_set():
            try:
                client, _address = self._sock.accept()
            except TimeoutError:
                continue
            except OSError:
                return
            channel = Channel(client, "server")
            try:
                self._handle(channel)
            except ProtocolError as error:
                self._failed(str(error))
            except Exception as error:  # noqa: BLE001 - one bad sync mustn't stop the server
                self._failed(f"Sync failed: {error}")
            finally:
                channel.close()

    def _failed(self, reason: str) -> None:
        if self._on_failed is not None:
            self._on_failed(reason)

    def _take_offer(self) -> PairingOffer | None:
        with self._lock:
            offer, self._offer = self._offer, None
        return offer if offer is not None and offer.take() else None

    def _handle(self, channel: Channel) -> None:
        client = receive_hello(channel)
        replica = self._replica
        if client.profile != replica.profile_id:
            refuse(channel, "This computer has a different profile open.")
            return
        hello = new_hello(client.mode, replica.profile_id, replica.device, replica.name)
        if client.mode == PAIR:
            offer = self._take_offer()
            if offer is None:
                refuse(channel, "That pairing code has expired. Show a new one on the computer.")
                return
            server_handshake(channel, client, hello, pairing_key(offer.code))
            send_bundle(channel, self._run(offer.bundle))
            if self._on_paired is not None:
                self._on_paired(client.name)
            return
        assert client.mode == SYNC
        if client.device in ("", replica.device):
            refuse(channel, "That device needs to be paired again.")
            return
        if not replica.welcome(client.device):
            refuse(channel, "This phone was unlinked. Remove the profile here and pair it again.")
            return
        server_handshake(channel, client, hello, replica.derive_key)
        result = server_session(channel, replica, client)
        if self._on_synced is not None:
            self._on_synced(result)
