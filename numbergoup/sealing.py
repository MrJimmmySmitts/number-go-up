"""Number Go Up's sealed format (sealbox's :class:`~sealbox.seal.Format`).

Every profile's key file, database, backups and sync messages are sealed in
it. These values are in files on people's computers and phones: never change
them, or nothing made before would open.
"""

from __future__ import annotations

from sealbox.seal import Format

FORMAT = Format(
    name="Number Go Up",
    magic=b"NGU\x01",
    recovery_info=b"numbergoup recovery key v1",
)
