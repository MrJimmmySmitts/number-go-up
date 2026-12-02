"""Change stamps: a hybrid logical clock that orders edits across devices.

A stamp is ``<milliseconds>-<counter>-<device>``, fixed width, so stamps sort
as plain strings: by time, then counter, then device. The clock never goes
backwards, even if the wall clock does, and :meth:`HybridClock.observe` moves
it past stamps seen from other devices, so a later edit always gets a larger stamp.
"""

from __future__ import annotations

import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass

DEVICE_ID_LENGTH = 16  # hex characters
MAX_COUNTER = 0xFFFF


def new_device_id() -> str:
    """Return a random id for a new device."""
    return secrets.token_hex(DEVICE_ID_LENGTH // 2)


def wall_millis() -> int:
    """Return the wall-clock time in milliseconds."""
    return time.time_ns() // 1_000_000


@dataclass(frozen=True, order=True)
class Stamp:
    """One point on the clock."""

    millis: int
    counter: int
    device: str

    @property
    def text(self) -> str:
        """Return the stamp as stored."""
        return f"{self.millis:013d}-{self.counter:04x}-{self.device}"

    @classmethod
    def parse(cls, text: str) -> Stamp:
        """Read a stored stamp; raises ``ValueError`` if it isn't one."""
        millis, counter, device = text.split("-")
        if len(millis) != 13 or len(counter) != 4 or len(device) != DEVICE_ID_LENGTH:
            raise ValueError(f"not a stamp: {text!r}")
        int(device, 16)
        return cls(int(millis), int(counter, 16), device)


class HybridClock:
    """Hands out increasing stamps for one device."""

    def __init__(self, device: str, *, now: Callable[[], int] | None = None) -> None:
        """Make stamps for ``device``; ``now`` returns the wall clock in milliseconds."""
        if len(device) != DEVICE_ID_LENGTH:
            raise ValueError(f"not a device id: {device!r}")
        self._device = device
        self._now = now if now is not None else wall_millis
        self._millis = 0
        self._counter = 0

    @property
    def device(self) -> str:
        """Return this device's id."""
        return self._device

    def next(self) -> str:
        """Return a new stamp, later than every one before it."""
        now = self._now()
        if now > self._millis:
            self._millis, self._counter = now, 0
        else:
            self._advance()
        return Stamp(self._millis, self._counter, self._device).text

    def observe(self, text: str) -> None:
        """Move past ``text`` (a stamp from storage or another device). Bad stamps are ignored."""
        try:
            seen = Stamp.parse(text)
        except ValueError:
            return
        self._millis, self._counter = max(
            (seen.millis, seen.counter), (self._millis, self._counter)
        )

    def _advance(self) -> None:
        if self._counter < MAX_COUNTER:
            self._counter += 1
        else:  # more than 65,535 stamps in one millisecond: borrow the next one
            self._millis += 1
            self._counter = 0
