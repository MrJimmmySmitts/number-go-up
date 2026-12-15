"""A device's secret store for tests (Remember me), kept in memory."""

from __future__ import annotations

from sealbox.device import DeviceKeyError


class MemoryKeys:
    """A device's secret store, in memory (tests only); can be told to fail."""

    def __init__(self) -> None:
        self.kept: dict[str, bytes] = {}
        self.broken = False

    def save(self, name: str, secret: bytes) -> None:
        if self.broken:
            raise DeviceKeyError("the store is locked")
        self.kept[name] = secret

    def load(self, name: str) -> bytes | None:
        if self.broken:
            raise DeviceKeyError("the store is locked")
        return self.kept.get(name)

    def forget(self, name: str) -> None:
        if self.broken:
            raise DeviceKeyError("the store is locked")
        self.kept.pop(name, None)
