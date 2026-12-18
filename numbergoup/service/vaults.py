"""Magical Locks' Vaults of the Ancients in the profile: each device's own, and the relics.

A vault in play is kept by mode in the profile (:mod:`numbergoup.storage.vaults`),
on this device only: the phone and the computer each have their own, as a vault
played on both could only be one or the other's. The relics and lore pages found
in any vault are the arcanist's collection, so they're noted in the ledger under
``locks`` (an entry a relic, the first time it's found), which syncs like
everything else. A relic another device noted is taken only if Magical Locks
knows it: what comes from another device is checked.
"""

from __future__ import annotations

from collections.abc import Callable, Collection
from datetime import datetime

from magicallocks.relics import BY_KEY

from numbergoup.games.ledger import utc_now
from numbergoup.service.hub import Hub
from numbergoup.storage.ledger import LedgerStore
from numbergoup.storage.vaults import VaultStore

GAME = "locks"
"""Magical Locks' entries in the ledger (never change it: collections depend on it)."""

RELIC = "relic"
"""The action noting a relic found (its data: ``{"key": ...}``)."""


class VaultService:
    """The vaults in play on this device, and the relics found on every device."""

    def __init__(self, hub: Hub, now: Callable[[], datetime] = utc_now) -> None:
        """Work with ``hub``'s database; ``now`` gives the time, in UTC."""
        self._now = now
        self._vaults = VaultStore(hub.database)
        self._ledger = LedgerStore(hub.database)

    def form(self, mode: str) -> str | None:
        """Return the JSON of ``mode``'s vault in play (``None``: none)."""
        return self._vaults.form(mode)

    def keep(self, mode: str, form: str) -> None:
        """Keep ``form`` as ``mode``'s vault in play."""
        self._vaults.keep(mode, form, self._now())

    def drop(self, mode: str) -> None:
        """Let ``mode``'s vault go (opened, or abandoned): the next is a new one."""
        self._vaults.drop(mode)

    def relics(self) -> list[str]:
        """Return the relics found in every vault (known ones only), in the order found."""
        found: list[str] = []
        for entry in sorted(self._ledger.entries(GAME), key=lambda entry: entry.at):
            key = entry.data.get("key") if entry.action == RELIC else None
            if isinstance(key, str) and key in BY_KEY and key not in found:
                found.append(key)
        return found

    def note_relics(self, keys: Collection[str]) -> list[str]:
        """Note the relics in ``keys`` not noted before (known ones only); return them."""
        have = set(self.relics())
        new = sorted(key for key in set(keys) if key in BY_KEY and key not in have)
        at = self._now()
        for key in new:
            self._ledger.add(GAME, RELIC, at, {"key": key})
        return new
