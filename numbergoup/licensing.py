"""Number Go Up's licence keys (sealbox's :mod:`~sealbox.licence`) and what they unlock.

The free version is the core: tasks, the journal, notes, the character and syncing. A
key for the full edition adds the :class:`Feature` members. Keys are checked
offline, against the public key in ``data/licence-public.key``; the private key
that makes them is the seller's and never in this repository
(``tools/licence_keys.py``).

:data:`STYLE` is in keys people have bought: never change it, or none of them
would open.
"""

from __future__ import annotations

import binascii
from enum import Enum
from importlib import resources

from sealbox.licence import KeyStyle, Licence, LicenceError, read_key

STYLE = KeyStyle(prefix="NGU1", product="number-go-up")
FULL = "full"
"""The edition that unlocks every feature."""

PUBLIC_KEY_FILE = "licence-public.key"
STORE_URL = ""
"""Where the full version is sold (none yet: the screens leave the link out)."""

BLOCKED_SERIALS: frozenset[int] = frozenset()
"""Serial numbers of keys shared publicly: they stop working from the next version."""


class Feature(Enum):
    """A part of the app the full version unlocks: (its name to people, what it adds)."""

    QUEST_BOARD = ("Quest Board", "quests of steps, from your own guides")
    COFFERS = ("Coffers", "savings goals, income and spending")
    CALENDAR = ("Calendar", "events and day notes")
    GAMES = ("Side Quests", "the seven games")

    def __init__(self, label: str, adds: str) -> None:
        """Unpack the member's value into named attributes."""
        self.label = label
        self.adds = adds


EDITIONS: dict[str, frozenset[Feature]] = {FULL: frozenset(Feature)}
"""What each edition unlocks. An edition this version doesn't know unlocks nothing."""


def public_key() -> bytes | None:
    """Return the public key keys are checked against, or ``None`` if this build has none."""
    try:
        text = resources.files("numbergoup.data").joinpath(PUBLIC_KEY_FILE).read_text()
        key = bytes.fromhex(text.strip())
    except (FileNotFoundError, ValueError, binascii.Error):
        return None
    return key if len(key) == 32 else None


def check_key(text: object, public: bytes | None = None) -> Licence:
    """Return the licence the key ``text`` holds, if it's genuine and not blocked.

    ``public`` is the key to check against (this build's, if not given).

    Raises:
        LicenceError: With a reason a person can act on.
    """
    public = public if public is not None else public_key()
    if public is None:
        raise LicenceError("This copy of Number Go Up can't check licence keys.")
    licence = read_key(public, text, STYLE)
    if licence.serial in BLOCKED_SERIALS:
        raise LicenceError("That key was shared publicly and no longer works.")
    return licence


def unlocks(licence: Licence | None) -> frozenset[Feature]:
    """Return the features ``licence`` unlocks (none for no licence)."""
    if licence is None:
        return frozenset()
    return EDITIONS.get(licence.edition, frozenset())
