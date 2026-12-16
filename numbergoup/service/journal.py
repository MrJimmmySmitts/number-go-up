"""The journal, which also scores itself as a task as bullets are added."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace
from datetime import date, timedelta

from numbergoup.domain.constants import MAX_BULLET_LENGTH
from numbergoup.domain.errors import UserError
from numbergoup.domain.journal import JournalEntry, JournalState, journal_tier, next_journal_tier
from numbergoup.domain.progress import Outcome
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.streaks import current_streak, run_ending, streak_bonus
from numbergoup.domain.text import clean_text
from numbergoup.service.hub import TOPIC_JOURNAL, TOPIC_JOURNAL_XP, Hub
from numbergoup.service.progress import ProgressService, Snapshot
from numbergoup.storage.journal import JournalStore
from numbergoup.storage.logs import LogStore
from numbergoup.storage.tasks import TaskStore


class JournalService:
    """Reads and edits journal bullets, re-scoring the day's journal after each change."""

    def __init__(self, hub: Hub, progress: ProgressService) -> None:
        """Work with ``hub``; ``progress`` reports what each change earned."""
        self._hub = hub
        self._progress = progress
        self._journal_store = JournalStore(hub.database, hub.local_now)
        self._task_store = TaskStore(hub.database)
        self._log_store = LogStore(hub.database, hub.local_now)
        self.last_outcome: tuple[JournalState, Outcome] | None = None
        """The journal's state and what it earned after the most recent change."""

    def entries_on(self, day: date) -> list[JournalEntry]:
        """Return a day's bullets in order."""
        return self._journal_store.journal_on(day)

    def days(self) -> set[date]:
        """Return every date that has bullets."""
        return set(self._journal_store.journal_counts())

    def state(self, day: date | None = None) -> JournalState:
        """Return how the journal is doing as a task on ``day`` (default today)."""
        day = day or self._hub.today()
        counts = self._journal_store.journal_counts()
        bullets = counts.get(day, 0)
        written = set(counts)
        earlier = run_ending(written, day - timedelta(days=1))
        streak = earlier + 1 if bullets else current_streak(written, day)
        return JournalState(
            day, bullets, journal_tier(bullets), next_journal_tier(bullets), streak,
            streak_bonus(earlier + 1),
        )  # fmt: skip

    def entry(self, entry_id: int) -> JournalEntry:
        """Return one bullet."""
        entry = self._journal_store.journal_entry(entry_id)
        if entry is None:
            raise UserError("That bullet no longer exists.")
        return entry

    def add(self, day: date, text: str, after_id: int | None = None) -> JournalEntry:
        """Add a bullet to ``day``, straight after ``after_id`` or else first."""
        clean = clean_text(text, "A bullet", MAX_BULLET_LENGTH)
        before = self._progress.snapshot(words=True)
        if after_id is None:
            first = self._journal_store.first_position(day)
            position = 1.0 if first is None else first - 1.0
        else:
            after = self.entry(after_id)
            following = self._journal_store.position_after(day, after.position)
            position = (
                after.position + 1.0 if following is None else ((after.position + following) / 2)
            )
        entry = self._journal_store.insert_journal(day, clean, position)
        self._sync(day, notify=False)
        self._celebrate(before)
        self._hub.notify(TOPIC_JOURNAL_XP)
        return entry

    def _celebrate(self, before: Snapshot) -> None:
        """Add to the latest outcome what writing a bullet did since ``before``.

        Re-scoring the day's journal compares only its log; a new bullet also counts
        towards the journal's records, its streak and the words written.
        """
        if self.last_outcome is None:
            return
        state, outcome = self.last_outcome
        whole = self._progress.outcome(before, 0, 0, None, None)
        self.last_outcome = (
            state,
            replace(
                outcome,
                xp=outcome.xp + whole.xp,  # the rewards for records only the bullet broke
                coin=whole.coin,  # everything since ``before``: the log's and the rewards'
                character_level_up=outcome.character_level_up or whole.character_level_up,
                new_records=whole.new_records,
                milestones=whole.milestones,
            ),
        )

    def update(self, entry_id: int, text: str) -> None:
        """Change what a bullet says."""
        self.entry(entry_id)
        self._journal_store.update_journal(
            entry_id, clean_text(text, "A bullet", MAX_BULLET_LENGTH)
        )
        self._hub.notify(TOPIC_JOURNAL)

    def delete(self, entry_id: int) -> None:
        """Remove a bullet."""
        entry = self.entry(entry_id)
        self._journal_store.delete_journal(entry_id)
        self._sync(entry.day)

    def move(self, entry_id: int, day: date) -> None:
        """File a bullet under another date, at the end of that day."""
        entry = self.entry(entry_id)
        if entry.day == day:
            raise UserError("That bullet is already on that day.")
        last = self._journal_store.last_position(day)
        self._journal_store.move_journal(entry_id, day, 1.0 if last is None else last + 1.0)
        self._sync(entry.day, notify=False)
        self._sync(day)

    def tiers(self) -> dict[date, Rarity]:
        """Return the tier each day's journal reached, for days with bullets."""
        tiers = {}
        for day, count in self._journal_store.journal_counts().items():
            tier = journal_tier(count)
            if tier is not None:
                tiers[day] = tier
        return tiers

    def rescore(self, days: Iterable[date]) -> None:
        """Re-score days whose bullets changed on another device (after a sync)."""
        kept = self.last_outcome
        for day in sorted(days):
            self._sync(day, notify=False)
        self.last_outcome = kept

    def _sync(self, day: date, *, notify: bool = True) -> None:
        """Re-score a day's journal as a task after its bullets change."""
        task = self._task_store.journal_task()
        before = self._progress.snapshot()
        state = self.state(day)
        xp = state.reward if state.tier else 0
        self._log_store.set_log(task.id, day, {task.skills[0]: xp} if xp else {})
        outcome = self._progress.outcome(before, xp, state.bonus_percent, state.tier, task)
        self.last_outcome = (state, outcome)
        if notify:
            self._hub.notify(TOPIC_JOURNAL_XP)
