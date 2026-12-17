"""The desktop's side: listen for linked phones (to sync) and new ones (to pair).

The server runs on its own thread and handles one connection at a time.
Database work goes through ``run``, so the app can do it on the thread that
owns the profile (the Qt UI passes a function that does); the default runs it
straight away.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from numbergoup.sync.channel import Channel
from numbergoup.sync.handshake import (
    PAIR,
    SYNC,
    new_hello,
    receive_hello,
    refuse,
    server_handshake,
)
from numbergoup.sync.listener import Listener
from numbergoup.sync.pairing import LinkBundle, PairingOffer, pairing_key, send_bundle
from numbergoup.sync.session import GuardedReplica, Replica, Runner, SyncResult, server_session

DEFAULT_PORT = 47474
UNLINKED = (
    "The computer unlinked this phone, so it won't sync. On the computer, open Link a phone"
    " and choose Let it sync again beside this phone, then sync here."
)
"""What an unlinked phone is told: how to fix it on the computer, keeping its copy."""
GIVE_HERE_INSTEAD = (
    "This computer is open to sync, not to take a profile. On its list of profiles, choose"
    " Add a profile from a phone, then try again."
)
"""What a phone giving its profile to the sync port is told (only that screen takes one)."""
_T = TypeVar("_T")


def run_here(work: Callable[[], _T]) -> _T:
    """Run ``work`` on the calling thread (the default runner)."""
    return work()


class SyncServer(Listener[PairingOffer]):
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
        super().__init__(
            (host, port),
            backlog=4,
            thread_name="numbergoup-sync",
            failure="Sync failed",
            on_failed=on_failed,
        )
        self._replica = GuardedReplica(replica, run)
        self._run = run
        self._on_synced = on_synced
        self._on_paired = on_paired

    def offer_pairing(self, bundle: Callable[[], LinkBundle]) -> PairingOffer:
        """Start accepting a new phone with a fresh code (any earlier code stops working)."""
        return self._show(PairingOffer(self._replica.profile_id, bundle))

    def cancel_pairing(self) -> None:
        """Stop accepting new phones."""
        self._hide()

    def _handle(self, channel: Channel) -> None:
        client = receive_hello(channel)
        replica = self._replica
        if client.profile != replica.profile_id:
            refuse(channel, "This computer has a different profile open.")
            return
        hello = new_hello(client.mode, replica.profile_id, replica.device, replica.name)
        if client.mode == PAIR:
            offer = self._take_code()
            if offer is None:
                refuse(channel, "That pairing code has expired. Show a new one on the computer.")
                return
            server_handshake(channel, client, hello, pairing_key(offer.code))
            bundle: LinkBundle = self._run(offer.bundle)
            send_bundle(channel, bundle)
            if bundle.device and bundle.upto:
                # The copy has everything up to here: the first sync can start from it.
                replica.confirmed(bundle.device, client.name, bundle.upto)
            if self._on_paired is not None:
                self._on_paired(client.name)
            return
        if client.mode != SYNC:  # a phone giving its profile: that's another screen's port
            refuse(channel, GIVE_HERE_INSTEAD)
            return
        if client.device in ("", replica.device):
            refuse(channel, "That device needs to be paired again.")
            return
        if not replica.welcome(client.device):
            refuse(channel, UNLINKED)
            return
        server_handshake(channel, client, hello, replica.derive_key)
        result = server_session(channel, replica, client)
        if self._on_synced is not None:
            self._on_synced(result)
