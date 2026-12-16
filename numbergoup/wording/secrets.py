"""What Records' Secrets tab says (shared by both UIs, no toolkit).

Every secret has a place, in order: one found shows its name, what found it and when;
one not found yet shows only ``???``, so what it's for stays a surprise.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date

from numbergoup.domain.secrets import SECRETS, Secret
from numbergoup.wording.records import Tile, when

UNKNOWN = "???"
NOT_YET = "Not found yet"


def found_text(found: int) -> str:
    """Return the tab's heading: ``SECRETS · 3 OF 26 FOUND``."""
    return f"SECRETS  ·  {found} OF {len(SECRETS)} FOUND"


def secret_tiles(found: Mapping[Secret, date], today: date) -> list[Tile]:
    """Return a tile for every secret: what found it, or ``???`` (the desktop's)."""
    return [
        Tile(secret.name.upper(), "Found", when(found[secret], today), secret.told)
        if secret in found
        else Tile(UNKNOWN, UNKNOWN, "", NOT_YET)
        for secret in SECRETS
    ]


def secret_lines(found: Mapping[Secret, date], today: date) -> tuple[tuple[str, str], ...]:
    """Return a line for every secret, (label, value), as the phone lists them."""
    return tuple(
        (secret.name, f"{secret.told}  ·  {when(found[secret], today)}")
        if secret in found
        else (UNKNOWN, NOT_YET)
        for secret in SECRETS
    )
