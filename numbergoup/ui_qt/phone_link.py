"""The desktop's link to its phones: the sync listener, discovery and pairing codes.

:class:`PhoneLink` owns the :class:`~numbergoup.sync.server.SyncServer` and the
discovery :class:`~numbergoup.sync.discovery.Responder`. The server runs on its
own thread; its database work comes back to the UI thread through a
:class:`~numbergoup.ui_qt.runner.UiRunner`, and what happens is reported with
Qt signals (delivered on the UI thread).

Nothing listens until :meth:`PhoneLink.start`, which the app calls when the
profile has linked phones or the "Link a phone" window opens. Listening on the
network is what makes Windows ask about the firewall, so people without a
phone never see that.
"""

from __future__ import annotations

import contextlib
import re
import socket
from collections.abc import Callable

from PySide6.QtCore import QObject, Qt, Signal, SignalInstance

from numbergoup.service.book import Book
from numbergoup.service.replica import BookReplica
from numbergoup.service.turned_away import UnlinkedPhone
from numbergoup.sync.changes import Change
from numbergoup.sync.discovery import DISCOVERY_PORT, Responder, local_address
from numbergoup.sync.merge import MergeResult
from numbergoup.sync.pairing import Invite, LinkBundle, PairingOffer
from numbergoup.sync.peers import Peer
from numbergoup.sync.server import DEFAULT_PORT, SyncServer
from numbergoup.ui_qt.runner import UiRunner

MAX_NAME_LENGTH = 40


def computer_name() -> str:
    """Return a name for this computer, as phones will show it."""
    name = re.sub(r"\s+", " ", socket.gethostname()).strip()[:MAX_NAME_LENGTH]
    return name or "Computer"


class _DesktopReplica(BookReplica):
    """The open profile, saving the window's unsaved typing before a merge."""

    def __init__(self, book: Book, profile_id: str, name: str, prepare: Callable[[], None]):
        super().__init__(book, profile_id, name)
        self._prepare = prepare

    def incoming(self, changes: list[Change], peer: str) -> MergeResult:
        if changes:
            self._prepare()
        return super().incoming(changes, peer)


class PhoneLink(QObject):
    """Syncing and pairing for one open profile."""

    synced = Signal(object)
    """A phone finished syncing (a :class:`~numbergoup.sync.session.SyncResult`)."""
    paired = Signal(str)
    """A new phone took a copy of the profile (its name)."""
    failed = Signal(str)
    """A connection failed (why)."""

    # The server's thread reports here; these are relayed on the UI thread only
    # while it's still listening, so nothing arrives after :meth:`stop`.
    _synced_from_server = Signal(object)
    _paired_from_server = Signal(str)
    _failed_from_server = Signal(str)

    def __init__(
        self,
        book: Book,
        profile_id: str,
        bundle: Callable[[], LinkBundle],
        *,
        prepare: Callable[[], None] = lambda: None,
        name: str | None = None,
        host: str = "",
        port: int = DEFAULT_PORT,
        find_port: int = DISCOVERY_PORT,
        parent: QObject | None = None,
    ) -> None:
        """Link ``book`` (profile ``profile_id``).

        ``bundle`` makes the copy a new phone receives, ``prepare`` saves
        unsaved typing before phone changes are merged, and ``host``, ``port``
        and ``find_port`` say where to listen (tests use localhost and port 0).
        """
        super().__init__(parent)
        self._book = book
        self._bundle = bundle
        self._replica = _DesktopReplica(book, profile_id, name or computer_name(), prepare)
        self._host = host
        self._port = port
        self._find_port = find_port
        self._runner: UiRunner | None = None
        self._server: SyncServer | None = None
        self._responder: Responder | None = None
        self._offer: PairingOffer | None = None
        for inner, outer in (
            (self._synced_from_server, self.synced),
            (self._paired_from_server, self.paired),
            (self._failed_from_server, self.failed),
        ):
            inner.connect(self._relay(outer), Qt.ConnectionType.QueuedConnection)

    def _relay(self, outer: SignalInstance) -> Callable[[object], None]:
        def relay(value: object) -> None:
            if self._server is not None:
                outer.emit(value)

        return relay

    # ----- listening -----

    @property
    def running(self) -> bool:
        """Return whether it's listening for phones."""
        return self._server is not None

    @property
    def port(self) -> int:
        """Return the port phones sync on (0 when it isn't listening)."""
        return self._server.port if self._server is not None else 0

    def start(self) -> None:
        """Start listening (``OSError`` if it can't). Does nothing if it already is."""
        if self._server is not None:
            return
        runner = UiRunner(self)
        server = None
        for port in dict.fromkeys((self._port, 0)):  # the usual port, else any free one
            server = SyncServer(
                self._replica,
                host=self._host,
                port=port,
                run=runner,
                on_synced=self._synced_from_server.emit,
                on_paired=self._paired_from_server.emit,
                on_failed=self._failed_from_server.emit,
            )
            try:
                server.start()
                break
            except OSError:
                server = None
                if port == 0:
                    raise
        assert server is not None
        self._runner, self._server = runner, server
        responder = Responder(
            self._replica.profile_id,
            server.port,
            host=self._host,
            port=self._find_port,
            pairing=lambda: self.seconds_left > 0,
        )
        with contextlib.suppress(OSError):  # phones can still use the address from the QR
            responder.start()
            self._responder = responder

    def stop(self) -> None:
        """Stop listening; waiting database work is dropped, not waited for."""
        if self._runner is not None:
            self._runner.close()
        if self._responder is not None:
            self._responder.stop()
        if self._server is not None:
            self._server.stop()
        self._runner = self._server = self._responder = None
        self._offer = None

    # ----- pairing -----

    def offer(self) -> Invite:
        """Start listening if needed and return a fresh invite (any earlier code stops)."""
        self.start()
        assert self._server is not None
        self._offer = self._server.offer_pairing(self._bundle)
        return self._offer.invite(self._host or local_address(), self._server.port)

    def cancel_offer(self) -> None:
        """Stop accepting new phones."""
        if self._server is not None:
            self._server.cancel_pairing()
        self._offer = None

    @property
    def seconds_left(self) -> float:
        """Return how long the current code has left (0 if there isn't one)."""
        return self._offer.seconds_left if self._offer is not None else 0.0

    # ----- linked phones -----

    def devices(self) -> list[Peer]:
        """Return the phones that have synced with this profile."""
        return self._book.linked_devices()

    def unlink(self, device: str, name: str = "") -> None:
        """Forget a phone (called ``name``) and turn it away from now on."""
        self._book.unlink(device, name)

    def unlinked(self) -> list[UnlinkedPhone]:
        """Return the phones turned away, which can be let sync again."""
        return self._book.unlinked_phones()

    def relink(self, device: str) -> None:
        """Let an unlinked phone sync again, with the copy it already has."""
        self._book.relink(device)
