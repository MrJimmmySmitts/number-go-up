"""Linked devices, and how far each one has got with this device's changes.

For each peer we keep ``synced_to``: it has every change here stamped up to
that, so the next sync sends only :func:`~numbergoup.sync.changes.changes_since`
it. Record it only once the peer confirms it merged them.

Merged rows keep their original (older) stamps. So when changes arrive from one
device, every *other* peer is rewound to just before the oldest of them, or a
third device that already synced past those stamps would never get them.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from numbergoup.domain.clock import DEVICE_ID_LENGTH
from numbergoup.domain.text import now_text


@dataclass(frozen=True)
class Peer:
    """A linked device."""

    device: str
    name: str
    synced_to: str
    last_synced: str | None


def peers(connection: sqlite3.Connection) -> list[Peer]:
    """Return every linked device, by name."""
    rows = connection.execute(
        "SELECT device, name, synced_to, last_synced FROM peers ORDER BY name, device"
    )
    return [Peer(*row) for row in rows]


def synced_to(connection: sqlite3.Connection, device: str) -> str:
    """Return the stamp ``device`` has this device's changes up to (``''`` for none yet)."""
    row = connection.execute("SELECT synced_to FROM peers WHERE device = ?", (device,)).fetchone()
    return str(row[0]) if row else ""


def record_sent(connection: sqlite3.Connection, device: str, name: str, stamp: str) -> None:
    """Note that ``device`` (called ``name``) has merged this device's changes up to ``stamp``."""
    if len(device) != DEVICE_ID_LENGTH:
        raise ValueError("That isn't a device id.")
    connection.execute(
        "INSERT INTO peers (device, name, synced_to, last_synced) VALUES (?, ?, ?, ?)"
        " ON CONFLICT (device) DO UPDATE SET name = excluded.name,"
        " synced_to = max(synced_to, excluded.synced_to), last_synced = excluded.last_synced",
        (device, name, stamp, now_text()),
    )


def rewind_others(connection: sqlite3.Connection, source: str, earliest: str) -> None:
    """Make every peer but ``source`` get changes from ``earliest`` on again.

    ``earliest`` minus its last character sorts just before it (a prefix sorts
    first), and sending a few changes twice does no harm.
    """
    before = earliest[:-1]
    connection.execute(
        "UPDATE peers SET synced_to = ? WHERE device != ? AND synced_to > ?",
        (before, source, before),
    )


def forget(connection: sqlite3.Connection, device: str) -> None:
    """Unlink a device."""
    connection.execute("DELETE FROM peers WHERE device = ?", (device,))
