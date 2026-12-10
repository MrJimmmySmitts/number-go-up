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

from collections.abc import Callable

from numbergoup.sync.channel import Channel, ProtocolError
from numbergoup.sync.handshake import (
    GIVE,
    new_hello,
    receive_hello,
    refuse,
    server_handshake,
)
from numbergoup.sync.listener import Listener
from numbergoup.sync.pairing import LinkBundle, OneTimeCode, pairing_key, receive_bundle

Keep = Callable[[LinkBundle], object]
NOT_GIVING = "This computer is waiting for a profile from a phone. Open the profile there first."
EXPIRED = "That code has expired. Show a new one on the computer."


def _run_here(work: Callable[[], object]) -> object:
    return work()


class ProfileReceiver(Listener[OneTimeCode]):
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
        super().__init__(
            (host, port),
            backlog=2,
            thread_name="numbergoup-take",
            failure="Taking the profile failed",
            on_failed=on_failed,
        )
        self._name = name
        self._keep = keep
        self._run = run
        self._on_received = on_received

    def offer(self) -> OneTimeCode:
        """Show a fresh code (any earlier one stops working)."""
        return self._show(OneTimeCode())

    def cancel(self) -> None:
        """Stop taking profiles."""
        self._hide()

    def _handle(self, channel: Channel) -> None:
        client = receive_hello(channel)
        if client.mode != GIVE:
            refuse(channel, NOT_GIVING)
            return
        offer = self._take_code()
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
