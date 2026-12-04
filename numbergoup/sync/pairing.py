"""Pairing: copying a profile to another device with a one-time code.

The desktop makes a :class:`PairingOffer` and shows an :class:`Invite` (as a QR
code, with the code underneath to type). The phone connects in ``pair`` mode;
the session key comes from the code, so only a device that has the code gets
through. The desktop then sends a :class:`LinkBundle`: the profile's key file
and its encrypted database. Both are still sealed by the profile's password,
so the copy is no use to anyone without it.

A profile made on the phone goes the other way: the computer shows a
:class:`OneTimeCode`, the phone connects in ``give`` mode and sends its own
bundle (see :mod:`numbergoup.sync.receiver`). Either way the computer shows the
code and the phone types it.

The bundle also names the device id the copy will use and the newest stamp in
it. The desktop records that the new device has everything up to that stamp,
so the first sync doesn't send the whole history back.

A code works once (the first attempt uses it up, right or wrong) and for five
minutes.
"""

from __future__ import annotations

import base64
import binascii
import re
import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from numbergoup.domain.errors import UserError
from numbergoup.sync.channel import Channel, ProtocolError
from numbergoup.sync.handshake import MAX_NAME_LENGTH, KeySource, RefusedError
from numbergoup.vault import derive_key

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no I, O, 0 or 1 to mix up
CODE_LENGTH = 10  # 50 bits
OFFER_SECONDS = 5 * 60
INVITE_PREFIX = "NGU1"
_ID = re.compile(r"[0-9a-f]{16}")


def new_code() -> str:
    """Return a fresh pairing code."""
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))


def normalise_code(text: str) -> str:
    """Return the code's letters, forgiving case, spaces and dashes; ``ValueError`` if not one."""
    cleaned = "".join(ch for ch in text.upper() if ch.isalnum())
    if len(cleaned) != CODE_LENGTH or not set(cleaned) <= set(CODE_ALPHABET):
        raise ValueError(f"A pairing code is {CODE_LENGTH} letters and numbers, like ABCDE-FGHJK.")
    return cleaned


def format_code(code: str) -> str:
    """Return ``code`` split in two for reading out, like ``ABCDE-FGHJK``."""
    half = CODE_LENGTH // 2
    return f"{code[:half]}-{code[half:]}"


def pairing_key(code: str) -> KeySource:
    """Return the handshake's key source for ``code``."""
    secret = normalise_code(code).encode("ascii")
    return lambda salt, info: derive_key(secret, salt, b"pairing code: " + info)


@dataclass(frozen=True)
class Invite:
    """What the desktop's QR code holds: where to connect, which profile, and the code."""

    host: str
    port: int
    profile: str
    code: str

    def to_text(self) -> str:
        """Return the invite as the QR code's text."""
        return f"{INVITE_PREFIX} {self.host} {self.port} {self.profile} {self.code}"

    @classmethod
    def parse(cls, text: str) -> Invite:
        """Read a QR code's text; raise ``ValueError`` if it isn't an invite."""
        parts = text.split()
        if len(parts) != 5 or parts[0] != INVITE_PREFIX:
            raise ValueError("That isn't a Number Go Up pairing code.")
        _prefix, host, port, profile, code = parts
        if not port.isdigit() or not 0 < int(port) < 65536 or not _ID.fullmatch(profile):
            raise ValueError("That isn't a Number Go Up pairing code.")
        return cls(host, int(port), profile, normalise_code(code))


@dataclass(frozen=True)
class LinkBundle:
    """A profile, copied for another device: its name, key file and encrypted database.

    A phone giving its profile also says who it is (``sender``, ``sender_name``),
    so the computer's copy starts out knowing the phone has everything in it.
    """

    profile_id: str
    name: str
    keys_json: str
    sealed: bytes
    device: str = ""  # the id the copy will use ('' to make its own)
    upto: str = ""  # the newest stamp in the copy
    sender: str = ""  # the device id of the one sending it ('' if it doesn't say)
    sender_name: str = ""

    def as_dict(self) -> dict[str, Any]:
        """Return the pairing details as JSON-ready data."""
        return {
            "profile": self.profile_id,
            "name": self.name,
            "keys": self.keys_json,
            "data": base64.b64encode(self.sealed).decode("ascii"),
            "device": self.device,
            "upto": self.upto,
            "sender": self.sender,
            "sender_name": self.sender_name,
        }

    @classmethod
    def from_dict(cls, raw: object) -> LinkBundle:
        """Read a bundle; raise :class:`ProtocolError` if it isn't one."""
        fields = raw if isinstance(raw, dict) else {}
        profile, name, keys, data = (fields.get(k) for k in ("profile", "name", "keys", "data"))
        device, upto = fields.get("device", ""), fields.get("upto", "")
        sender, sender_name = fields.get("sender", ""), fields.get("sender_name", "")
        if not (
            isinstance(profile, str)
            and _ID.fullmatch(profile)
            and isinstance(name, str)
            and isinstance(keys, str)
            and isinstance(data, str)
            and isinstance(device, str)
            and (device == "" or _ID.fullmatch(device))
            and isinstance(upto, str)
            and isinstance(sender, str)
            and (sender == "" or _ID.fullmatch(sender))
            and isinstance(sender_name, str)
            and len(sender_name) <= MAX_NAME_LENGTH
        ):
            raise ProtocolError("The other device sent a bad profile.")
        try:
            sealed = base64.b64decode(data, validate=True)
        except binascii.Error as error:
            raise ProtocolError("The other device sent a bad profile.") from error
        return cls(profile, name, keys, sealed, device, upto, sender, sender_name)


class OneTimeCode:
    """A code the computer is showing: it works once, for a few minutes."""

    def __init__(
        self, *, seconds: float = OFFER_SECONDS, now: Callable[[], float] = time.monotonic
    ) -> None:
        """Make a fresh code that lasts ``seconds``."""
        self.code = new_code()
        self._now = now
        self._expires = now() + seconds
        self._used = False

    @property
    def expired(self) -> bool:
        """Return whether the code can no longer be used."""
        return self._used or self._now() >= self._expires

    @property
    def seconds_left(self) -> float:
        """Return how long the code has left (0 once it's used or expired)."""
        return 0.0 if self._used else max(self._expires - self._now(), 0.0)

    def take(self) -> bool:
        """Use the code up; return whether it was still good."""
        good = not self.expired
        self._used = True
        return good


class PairingOffer(OneTimeCode):
    """A code the desktop is showing, waiting for a phone to take a copy of the profile."""

    def __init__(
        self,
        profile_id: str,
        bundle: Callable[[], LinkBundle],
        *,
        seconds: float = OFFER_SECONDS,
        now: Callable[[], float] = time.monotonic,
    ) -> None:
        """Offer ``profile_id``; ``bundle`` makes the copy when a phone connects."""
        super().__init__(seconds=seconds, now=now)
        self.profile_id = profile_id
        self.bundle = bundle

    def invite(self, host: str, port: int) -> Invite:
        """Return the invite to show for this offer."""
        return Invite(host, port, self.profile_id, self.code)


def send_bundle(channel: Channel, bundle: LinkBundle) -> None:
    """Send the copy (after the pairing handshake) and wait until it's received.

    :class:`RefusedError` if the other device couldn't keep it (with its reason).
    """
    channel.send({"bundle": bundle.as_dict()})
    reply = channel.receive()
    if isinstance(reply.get("error"), str):
        raise RefusedError(reply["error"])
    if reply != {"received": True}:
        raise ProtocolError("The other device didn't confirm it received the profile.")


def receive_bundle(
    channel: Channel, keep: Callable[[LinkBundle], object] = lambda _bundle: None
) -> LinkBundle:
    """Receive the copy (after the pairing handshake), ``keep`` it, then confirm.

    If ``keep`` raises :class:`UserError`, the sender is told why, and it's raised here too.
    """
    bundle = LinkBundle.from_dict(channel.receive().get("bundle"))
    try:
        keep(bundle)
    except UserError as error:
        channel.send({"error": str(error)})
        raise
    channel.send({"received": True})
    return bundle
