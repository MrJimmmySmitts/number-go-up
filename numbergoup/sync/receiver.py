"""The computer's side of taking a profile made on a phone.

While the login window shows a code (:meth:`ProfileReceiver.offer`), the
computer listens for a phone in ``give`` mode. The phone proves it has the code
in the handshake, then sends its :class:`~numbergoup.sync.pairing.LinkBundle`:
the profile, still sealed by its password. ``keep`` saves it (on the thread
that owns the profiles, through ``run``). If that fails, say because the
profile is already here, the phone is told why.

Afterwards the profile opens on the computer with the phone's password, and
syncs like any other: the phone's normal sync finds it once it's open.
"""

from __future__ import annotations

import socket
import threading
from collections.abc import Callable

from numbergoup.domain.errors import UserError
from numbergoup.sync.channel import Channel, ProtocolError
from numbergoup.sync.handshake import (
    GIVE,
    new_hello,
    receive_hello,
    refuse,
    server_handshake,
)
from numbergoup.sync.pairing import LinkBundle, OneTimeCode, pairing_key, receive_bundle

Keep = Callable[[LinkBundle], object]
NOT_GIVING = "This computer is waiting for a profile from a phone. Open the profile there first."
EXPIRED = "That code has expired. Show a new one on the computer."


def _run_here(work: Callable[[], object]) -> object:
    return work()


class ProfileReceiver:
    """Listens on a TCP port for one phone to give it a profile."""

    def __init__(
        self,
        name: str,
        keep: Keep,
        *,
        host: str = "",
        port: int = 0,
        run: Callable[[Callable[[], object]], object] = _run_here,
        on_received: Callable[[LinkBundle, str], None] | None = None,
        on_failed: Callable[[str], None] | None = None,
    ) -> None:
        """Take profiles as ``name`` (shown on the phone); ``keep`` saves each one.

        ``on_received`` gets the bundle and the phone's name, ``on_failed`` the
        reason a connection failed; both are called on the receiver's thread.
        """
        self._name = name
        self._keep = keep
        self._run = run
        self._address = (host, port)
        self._on_received = on_received
        self._on_failed = on_failed
        self._offer: OneTimeCode | None = None
        self._lock = threading.Lock()
        self._sock: socket.socket | None = None
        self._thread: threading.Thread | None = None
        self._stopping = threading.Event()

    @property
    def port(self) -> int:
        """Return the port it's listening on."""
        if self._sock is None:
            raise RuntimeError("The receiver isn't running.")
        return int(self._sock.getsockname()[1])

    @property
    def seconds_left(self) -> float:
        """Return how long the current code has left (0 if there isn't one)."""
        with self._lock:
            return self._offer.seconds_left if self._offer is not None else 0.0

    def start(self) -> None:
        """Start listening (``OSError`` if the port can't be used)."""
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            sock.bind(self._address)
            sock.listen(2)
            sock.settimeout(0.25)
        except OSError:
            sock.close()
            raise
        self._sock = sock
        self._thread = threading.Thread(target=self._serve, name="numbergoup-take", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Stop listening and wait for the thread to finish."""
        self._stopping.set()
        if self._thread is not None:
            self._thread.join(timeout=35)
        if self._sock is not None:
            self._sock.close()

    def offer(self) -> OneTimeCode:
        """Show a fresh code (any earlier one stops working)."""
        offer = OneTimeCode()
        with self._lock:
            self._offer = offer
        return offer

    def cancel(self) -> None:
        """Stop taking profiles."""
        with self._lock:
            self._offer = None

    def _take_offer(self) -> OneTimeCode | None:
        with self._lock:
            offer, self._offer = self._offer, None
        return offer if offer is not None and offer.take() else None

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
            except UserError as error:  # keeping it failed; the phone was told why
                self._failed(str(error))
            except Exception as error:  # noqa: BLE001 - one bad phone mustn't stop it
                self._failed(f"Taking the profile failed: {error}")
            finally:
                channel.close()

    def _failed(self, reason: str) -> None:
        if self._on_failed is not None:
            self._on_failed(reason)

    def _handle(self, channel: Channel) -> None:
        client = receive_hello(channel)
        if client.mode != GIVE:
            refuse(channel, NOT_GIVING)
            return
        offer = self._take_offer()
        if offer is None:
            refuse(channel, EXPIRED)
            return
        hello = new_hello(GIVE, client.profile, "", self._name)
        server_handshake(channel, client, hello, pairing_key(offer.code))

        def keep(bundle: LinkBundle) -> None:
            if bundle.profile_id != client.profile:
                raise ProtocolError("The phone sent a different profile.")
            self._run(lambda: self._keep(bundle))

        bundle = receive_bundle(channel, keep)
        if self._on_received is not None:
            self._on_received(bundle, client.name)
