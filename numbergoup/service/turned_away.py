"""The phones a profile turns away after they were unlinked, and letting one sync again.

Unlinking a phone turns its device id away (the ``sync.unlinked`` setting), and its
name is kept beside it (``sync.unlinked.names``) so the "Link a phone" window can
list it and let it sync again: an unlink pressed by mistake then costs nothing, not
the phone's copy and the work on it. Both settings stay on this device. A list from
before names were kept still reads, as phones without a name.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from numbergoup.domain.settings import UNLINKED_DEVICES, UNLINKED_NAMES
from numbergoup.service.hub import Hub

_DEVICE = re.compile(r"[0-9a-f]{16}")


@dataclass(frozen=True)
class UnlinkedPhone:
    """A phone this profile turns away: its device id, and its name ('' if not known)."""

    device: str
    name: str


class TurnedAway:
    """Reads and changes the list of unlinked phones in one profile's settings."""

    def __init__(self, hub: Hub) -> None:
        """Keep the list in ``hub``'s settings."""
        self._hub = hub

    def devices(self) -> set[str]:
        """Return the device ids turned away."""
        stored = self._hub.setting(UNLINKED_DEVICES, [])
        if not isinstance(stored, list):
            return set()
        return {item for item in stored if isinstance(item, str) and _DEVICE.fullmatch(item)}

    def phones(self) -> list[UnlinkedPhone]:
        """Return the phones turned away, by name."""
        names = self._names()
        found = [UnlinkedPhone(device, names.get(device, "")) for device in self.devices()]
        return sorted(found, key=lambda phone: (phone.name.casefold(), phone.device))

    def add(self, device: str, name: str) -> None:
        """Turn ``device`` (called ``name``) away from now on."""
        names = self._names()
        if name:
            names[device] = name
        self._save(self.devices() | {device}, names)

    def remove(self, device: str) -> None:
        """Let ``device`` sync again."""
        names = self._names()
        names.pop(device, None)
        self._save(self.devices() - {device}, names)

    def _names(self) -> dict[str, str]:
        stored = self._hub.setting(UNLINKED_NAMES, {})
        if not isinstance(stored, dict):
            return {}
        return {k: v for k, v in stored.items() if isinstance(k, str) and isinstance(v, str)}

    def _save(self, devices: set[str], names: dict[str, str]) -> None:
        self._hub.set_setting(UNLINKED_DEVICES, sorted(devices))
        self._hub.set_setting(UNLINKED_NAMES, {d: n for d, n in names.items() if d in devices})
