"""``Book``: builds every service for one database. It's what the UI is given."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import Any

from numbergoup.games.ledger import utc_now
from numbergoup.service.arcade import ArcadeService
from numbergoup.service.budget import BudgetService
from numbergoup.service.calendar import CalendarService
from numbergoup.service.challenges import ChallengeService
from numbergoup.service.charts import ChartService
from numbergoup.service.coin import CoinService
from numbergoup.service.glass import GlassService
from numbergoup.service.goals import GoalService
from numbergoup.service.hub import (
    TOPIC_ARCADE,
    TOPIC_BUDGET,
    TOPIC_COUNTING,
    TOPIC_EVENTS,
    TOPIC_JOURNAL,
    TOPIC_JOURNAL_XP,
    TOPIC_LICENCE,
    TOPIC_NOTES,
    TOPIC_PRIZES,
    TOPIC_QUESTS,
    TOPIC_SECRETS,
    TOPIC_TASKS,
    Hub,
    Listener,
)
from numbergoup.service.journal import JournalService
from numbergoup.service.licence import LicenceService
from numbergoup.service.notes import NoteService
from numbergoup.service.numbers import NumbersService
from numbergoup.service.prizes import PrizeService
from numbergoup.service.progress import ProgressService
from numbergoup.service.quest_board import QuestBoardService
from numbergoup.service.routine import RoutineService
from numbergoup.service.secrets import SecretsService
from numbergoup.service.shed import ShedService
from numbergoup.service.suggestions import SuggestionService
from numbergoup.service.tasks import TaskService
from numbergoup.service.turned_away import TurnedAway, UnlinkedPhone
from numbergoup.service.usage import UsageService
from numbergoup.service.vaults import VaultService
from numbergoup.storage.database import Database
from numbergoup.sync import peers
from numbergoup.sync.changes import Change, changes_for, changes_since
from numbergoup.sync.merge import MergeResult, merge


class Book:
    """One open profile's services. Every change is saved immediately.

    Each area has its own service: :attr:`journal`, :attr:`tasks`, :attr:`routine` (the
    routine survey), :attr:`challenges`, :attr:`notes`, :attr:`progress`, :attr:`coin`,
    :attr:`arcade` (the games' scores), :attr:`prizes` (the games' cosmetic boxes),
    :attr:`shed` (the Greenhouse), :attr:`vaults` (Magical Locks' vaults in play, and their
    relics), :attr:`glass` (The Hourglass's shards and crystals), :attr:`quest_board`,
    :attr:`usage` (what's done in the app), :attr:`secrets` and :attr:`licence`
    (what the full version unlocks). What they share
    (today's date, change notifications and preferences) is here too.
    """

    def __init__(
        self,
        database: Database,
        clock: Callable[[], date] = date.today,
        now: Callable[[], datetime] = utc_now,
        local_now: Callable[[], datetime] = datetime.now,
    ) -> None:
        """Work with ``database``; ``clock`` supplies today's date and ``now`` the time (UTC).

        ``local_now`` supplies the local time what's done is stamped with (the secrets of
        the hour read it).
        """
        self._db = database
        self._hub = Hub(database, clock, local_now)
        self._turned_away = TurnedAway(self._hub)
        self.progress = ProgressService(self._hub)
        self.usage = UsageService(self._hub)
        self.numbers = NumbersService(self._hub, self.usage)
        self.charts = ChartService(self._hub)
        self.secrets = SecretsService(self._hub, self.usage)
        self.journal = JournalService(self._hub, self.progress)
        self.tasks = TaskService(self._hub, self.progress)
        self.routine = RoutineService(self._hub)
        self.challenges = ChallengeService(self._hub, self.tasks)
        self.suggestions = SuggestionService(self._hub, self.tasks, self.routine)
        self.notes = NoteService(self._hub)
        self.calendar = CalendarService(self._hub)
        self.budget = BudgetService(self._hub)
        self.goals = GoalService(self._hub)
        self.coin = CoinService(self._hub)
        self.licence = LicenceService(self._hub)
        self.arcade = ArcadeService(self._hub, now)
        self.shed = ShedService(self._hub, self.arcade.level, now)
        self.vaults = VaultService(self._hub, now)
        self.glass = GlassService(self._hub, now)
        self.prizes = PrizeService(self._hub, now)
        self.quest_board = QuestBoardService(self._hub, self.progress, self.prizes)

    @property
    def notice(self) -> str | None:
        """Return a message about how the database was opened, if any."""
        return self._db.notice

    @property
    def data_folder(self) -> Path:
        """Return the folder for files shared by every profile, such as sounds."""
        return self._db.shared_folder

    def today(self) -> date:
        """Return today's date."""
        return self._hub.today()

    def subscribe(self, listener: Listener) -> None:
        """Call ``listener`` with a topic (``service.hub.TOPIC_*``) after every change."""
        self._hub.subscribe(listener)

    def setting(self, key: str, default: Any) -> Any:
        """Return a stored preference, or ``default`` if it isn't set."""
        return self._hub.setting(key, default)

    def set_setting(self, key: str, value: Any) -> None:
        """Store a preference. Listeners are not called."""
        self._hub.set_setting(key, value)

    def changes_since(self, since: str = "") -> list[Change]:
        """Return this profile's changes stamped after ``since``, to send to a linked device."""
        self.usage.save()
        return changes_since(self._db.connection, since)

    @property
    def device(self) -> str:
        """Return this copy's device id."""
        return self._db.clock.device

    def derive_key(self, salt: bytes, info: bytes) -> bytes:
        """Return a key derived from the profile's data key (for syncing)."""
        return self._db.derive_key(salt, info)

    def changes_for(self, peer: str) -> tuple[list[Change], str]:
        """Return the changes linked device ``peer`` hasn't had, and the newest stamp looked at."""
        self.usage.save()
        connection = self._db.connection
        return changes_for(connection, peer, peers.synced_to(connection, peer))

    def record_sent(self, peer: str, name: str, upto: str) -> None:
        """Note that ``peer`` (called ``name``) has merged our changes up to ``upto``."""
        with self._db.transaction() as connection:
            peers.record_sent(connection, peer, name, upto)

    def linked_devices(self) -> list[peers.Peer]:
        """Return the devices this profile has synced with."""
        return peers.peers(self._db.connection)

    def unlink(self, peer: str, name: str = "") -> None:
        """Forget a linked device (called ``name``) and turn it away from now on.

        It stays listed (:meth:`unlinked_phones`) so it can be let sync again
        with :meth:`relink`.
        """
        with self._db.transaction() as connection:
            peers.forget(connection, peer)
            self._turned_away.add(peer, name)

    def unlinked_devices(self) -> set[str]:
        """Return the device ids that were unlinked (they're turned away)."""
        return self._turned_away.devices()

    def unlinked_phones(self) -> list[UnlinkedPhone]:
        """Return the unlinked phones, by name, to list them."""
        return self._turned_away.phones()

    def relink(self, peer: str) -> None:
        """Let an unlinked device sync again; it gets everything on its next sync."""
        self._turned_away.remove(peer)

    def merge(self, changes: list[Change], *, source: str | None = None) -> MergeResult:
        """Merge a linked device's changes in, then re-score journal days they touched."""
        result = merge(self._db, changes, source=source)
        self.usage.reload()
        if result.journal_days:
            self.journal.rescore(result.journal_days)
        if result.applied:
            self._hub.reload_settings()
            for topic in (
                TOPIC_TASKS,
                TOPIC_JOURNAL,
                TOPIC_JOURNAL_XP,
                TOPIC_NOTES,
                TOPIC_EVENTS,
                TOPIC_BUDGET,
                TOPIC_ARCADE,
                TOPIC_PRIZES,
                TOPIC_QUESTS,
                TOPIC_SECRETS,
                TOPIC_COUNTING,
                TOPIC_LICENCE,
            ):
                self._hub.notify(topic)
        return result

    def back_up(self) -> Path | None:
        """Make today's backup copy of the database if it hasn't been made yet."""
        return self._db.back_up(self.today())

    def close(self) -> None:
        """Save what's waiting to be counted, then close the database."""
        self.usage.save()
        self._db.close()
