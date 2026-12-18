"""Magical Locks' Vaults of the Ancients, kept in the open profile (no toolkit).

:class:`KeptVaults` is the game's :class:`~magicallocks.arcanist.VaultKeeping`
over the profile (:mod:`numbergoup.service.vaults`), reached through
:class:`VaultAccess`: the book on the computer, the companion on the phone. A vault
is read and checked as Magical Locks keeps it (:mod:`magicallocks.vaultform`); one
that doesn't add up is let go, and a new one begins, saying why.

The vault hands itself over at most once a second while it changes. Each time,
the zones it changed are packed at once (a millisecond each), but the profile,
written whole and encrypted, is written only when something lasting happens (a
zone cleared or lost, a life, a find, a charm used), or every
:data:`KEEP_EVERY` seconds, and when the game is left (:meth:`KeptVaults.flush`).
So the most a vault can lose is that much of its play. A relic found is noted
at once.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Collection, Hashable
from typing import Any, Protocol

from magicallocks.lock import Closed
from magicallocks.modes import Mode
from magicallocks.vault import Vault
from magicallocks.vaultform import from_form, to_form
from savekit.check import DamagedError

KEEP_EVERY = 30.0
"""The most seconds of play a vault goes without being written, while nothing lasting happens."""

MOST_CHARACTERS = 2 * 1024 * 1024
"""The longest a kept vault may be (the profile's table refuses more)."""


class VaultAccess(Protocol):
    """What of the profile the vaults use (:class:`~numbergoup.service.vaults.VaultService`)."""

    def form(self, mode: str) -> str | None:
        """Return the JSON of ``mode``'s vault in play (``None``: none)."""
        ...

    def keep(self, mode: str, form: str) -> None:
        """Keep ``form`` as ``mode``'s vault in play."""
        ...

    def drop(self, mode: str) -> None:
        """Let ``mode``'s vault go."""
        ...

    def note_relics(self, keys: Collection[str]) -> list[str]:
        """Note the relics in ``keys`` not noted before; return them."""
        ...


def mode_name(mode: Mode) -> str:
    """Return the name ``mode``'s vault is kept by (``"hardcore"``: its key is empty)."""
    return mode.label.lower()


def lasting(vault: Vault) -> Hashable:
    """Return what, changed, is written at once: zones cleared and lives, finds, charms."""
    zones = tuple((state.cleared, state.lives) for state in vault.zones.values())
    hoard = vault.hoard
    return zones, len(hoard.found), tuple(hoard.charms.values()), frozenset(hoard.warded)


class KeptVaults:
    """The vaults kept in the profile through ``access``; what goes wrong is said to ``tell``."""

    def __init__(
        self,
        access: VaultAccess,
        tell: Callable[[str], None],
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """Keep the vaults through ``access``; ``clock`` gives seconds, to space the writes."""
        self._access = access
        self._tell = tell
        self._clock = clock
        self._written: dict[Mode, dict[str, Any]] = {}  # each mode's zones, as last packed
        self._waiting: dict[Mode, Vault] = {}  # changed, not yet written
        self._at: dict[Mode, float] = {}  # when each was last written
        self._lasting: dict[Mode, Hashable] = {}
        self._noted: set[str] = set()  # the relics noted (or found noted)

    def vault(self, seed: int, mode: Mode, closed: Closed | None) -> Vault:
        """Return the vault kept in ``mode`` (new, from ``seed``, if none), kept as it changes."""
        if closed is not None:
            return Vault(seed, closed, mode)
        self.flush()  # (one before it, still waiting)
        written: dict[str, Any] = {}
        self._written[mode] = written

        def keep(vault: Vault) -> None:
            self._keep(mode, vault)

        text = self._access.form(mode_name(mode))
        vault = Vault(seed, None, mode, keep)
        if text is not None:
            try:
                if len(text) > MOST_CHARACTERS:
                    raise DamagedError("too big")
                data = json.loads(text)
                vault = from_form(data, mode, None, keep)
                written.update(data.get("zones", {}))
            except ValueError as error:  # (DamagedError is one)
                self._tell(f"The kept vault was damaged ({error}), so a new one begins.")
                self._access.drop(mode_name(mode))
        self._at[mode], self._lasting[mode] = self._clock(), lasting(vault)
        return vault

    def forget(self, mode: Mode) -> None:
        """Let ``mode``'s kept vault go (abandoned): the next is a new one."""
        self._waiting.pop(mode, None)
        self._access.drop(mode_name(mode))

    def flush(self) -> None:
        """Write every vault changed and not yet written (the game is being left)."""
        for mode, vault in list(self._waiting.items()):
            self._write(mode, vault)

    def _keep(self, mode: Mode, vault: Vault) -> None:
        """Take ``vault`` as it's handed over: pack what changed, write it if it's time."""
        found = set(vault.hoard.relics) - self._noted
        if found:
            self._access.note_relics(found)
            self._noted |= found
        if vault.won:
            self._waiting.pop(mode, None)
            self._access.drop(mode_name(mode))
            return
        form = to_form(vault, self._written.setdefault(mode, {}))  # (packs the zones it changed)
        due = self._clock() - self._at.get(mode, 0.0) >= KEEP_EVERY
        if due or lasting(vault) != self._lasting.get(mode):
            self._write(mode, vault, form)
        else:
            self._waiting[mode] = vault

    def _write(self, mode: Mode, vault: Vault, form: dict[str, Any] | None = None) -> None:
        if form is None:
            form = to_form(vault, self._written.setdefault(mode, {}))
        self._access.keep(mode_name(mode), json.dumps(form, separators=(",", ":")))
        self._waiting.pop(mode, None)
        self._at[mode], self._lasting[mode] = self._clock(), lasting(vault)
