"""The phone app's state and actions, with no toolkit: what its screens call.

A :class:`Companion` holds the phone's profiles and the one that's open. Its
screens and a sync can run on different threads, so every use of the open
profile goes through one lock. Syncing finds the computer on the Wi-Fi (a UDP
broadcast), falling back to the last address that worked.

A profile can come from the computer (:meth:`Companion.pair`) or be made here
(:meth:`Companion.create`); one made here can later be given to a computer
(:meth:`Companion.give`), and then syncs with it like any other.

Each concern is its own part in :mod:`numbergoup.ui_mobile.companion_parts`:
:class:`~numbergoup.ui_mobile.companion_parts.open_profile.OpenProfile` (the
profiles and the lock, which the others build on),
:class:`~numbergoup.ui_mobile.companion_parts.linking.Linking`,
:class:`~numbergoup.ui_mobile.companion_parts.everyday.Everyday`,
:class:`~numbergoup.ui_mobile.companion_parts.writing.Writing` (the Journal and Notes),
:class:`~numbergoup.ui_mobile.companion_parts.games.Games`,
:class:`~numbergoup.ui_mobile.companion_parts.vaults.Vaults` (Magical Locks' vaults),
:class:`~numbergoup.ui_mobile.companion_parts.glass.Shards` (The Hourglass's unlocks),
:class:`~numbergoup.ui_mobile.companion_parts.diary.Diary` (the Calendar),
:class:`~numbergoup.ui_mobile.companion_parts.purse.Purse` (the Coffers),
:class:`~numbergoup.ui_mobile.companion_parts.quest_log.QuestLog` (the Quest Board) and
:class:`~numbergoup.ui_mobile.companion_parts.licensing.Licensing` (the full version).
This class joins them and sets up what they share.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path

from sealbox.keys import ScryptCost

from numbergoup.games.ledger import utc_now
from numbergoup.profiles import ProfileStore
from numbergoup.sync.discovery import BROADCAST, DISCOVERY_PORT
from numbergoup.ui_mobile.companion_parts.diary import Diary
from numbergoup.ui_mobile.companion_parts.everyday import Everyday
from numbergoup.ui_mobile.companion_parts.games import Games
from numbergoup.ui_mobile.companion_parts.glass import Shards
from numbergoup.ui_mobile.companion_parts.licensing import Licensing
from numbergoup.ui_mobile.companion_parts.linking import Linking
from numbergoup.ui_mobile.companion_parts.look import Look
from numbergoup.ui_mobile.companion_parts.purse import Purse
from numbergoup.ui_mobile.companion_parts.quest_log import QuestLog
from numbergoup.ui_mobile.companion_parts.vaults import Vaults
from numbergoup.ui_mobile.companion_parts.writing import Writing


class Companion(
    Linking, Everyday, Writing, Games, Vaults, Shards, Diary, Purse, QuestLog, Licensing, Look
):
    """The phone's profiles, the open one, and pairing and syncing it."""

    def __init__(
        self,
        folder: Path,
        *,
        name: str = "Phone",
        cost: ScryptCost | None = None,
        clock: Callable[[], date] = date.today,
        now: Callable[[], datetime] = utc_now,
        local_now: Callable[[], datetime] = datetime.now,
        targets: tuple[str, ...] = (BROADCAST,),
        find_port: int = DISCOVERY_PORT,
        find_seconds: float = 2.0,
    ) -> None:
        """Keep profiles in ``folder``; ``name`` is what computers call this phone.

        ``clock`` and ``now`` supply the date and time (UTC), and ``local_now`` the local
        time what's done is stamped with. ``targets``,
        ``find_port`` and ``find_seconds`` say how to look for the computer
        (tests use localhost).
        """
        self.store = ProfileStore(folder, cost=cost)
        self.use_device_keys(None)  # until the app gives it the phone's Keystore
        self.name = name
        self._clock = clock
        self._now = now
        self._local_now = local_now
        self._targets = targets
        self._find_port = find_port
        self._find_seconds = find_seconds
        self._lock = threading.RLock()
        self._book = None
        self._database = None
        self._profile = None
        self._paired_at = {}
        self._found = []
        self.changed = lambda: None
