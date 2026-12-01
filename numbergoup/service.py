"""Service: ``Book``, the operations the UI calls."""

from __future__ import annotations

import random
from collections.abc import Callable, Iterable
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from numbergoup.catalogue import (
    CATALOGUE,
    CHALLENGE_COUNT,
    REGULAR_MINIMUM,
    REGULAR_WINDOW_DAYS,
    CHALLENGE_WEIGHTS,
    guess_category,
)
from numbergoup.domain import (
    CHARACTER_XP_SCALE,
    Category,
    DutyState,
    EVERY_DAY,
    JournalEntry,
    JournalState,
    MAX_BULLET_LENGTH,
    Note,
    NoteColour,
    Outcome,
    Progress,
    Rarity,
    Records,
    Skill,
    Task,
    TaskKind,
    TaskState,
    UserError,
    clean_note,
    clean_text,
    current_streak,
    journal_tier,
    longest_streak,
    next_journal_tier,
    ordered_skills,
    progress_for,
    run_ending,
    streak_bonus,
    suggest_skills,
    weekday_bit,
    with_bonus,
)
from numbergoup.storage.database import Database
from numbergoup.storage.journal import JournalStore
from numbergoup.storage.logs import LogStore
from numbergoup.storage.notes import NoteStore
from numbergoup.storage.settings import SettingsStore
from numbergoup.storage.tasks import TaskStore


Listener = Callable[[str], None]
TOPIC_TASKS = "tasks"
TOPIC_JOURNAL = "journal"
TOPIC_JOURNAL_XP = "journal_xp"
TOPIC_NOTES = "notes"


class Book:
    """The operations the UI performs. Every change is saved immediately."""

    def __init__(self, database: Database, clock: Callable[[], date] = date.today) -> None:
        """Work with ``database``; ``clock`` supplies today's date."""
        self._db = database
        self._journal_store = JournalStore(database)
        self._task_store = TaskStore(database)
        self._log_store = LogStore(database)
        self._note_store = NoteStore(database)
        self._prefs_store = SettingsStore(database)
        self._clock = clock
        self._settings = self._prefs_store.settings()
        self._listeners: list[Listener] = []
        self.last_journal_outcome: tuple[JournalState, Outcome] | None = None

    @property
    def notice(self) -> str | None:
        """Return a message about how the database was opened, if any."""
        return self._db.notice

    @property
    def data_folder(self) -> Path:
        """Return the folder for files shared by every profile, such as sounds."""
        return self._db.shared_folder

    # ----- general -----

    def today(self) -> date:
        """Return today's date."""
        return self._clock()

    def subscribe(self, listener: Listener) -> None:
        """Call ``listener`` with a topic after every change.

        ``tasks`` means XP or the catalogue changed, ``journal_xp`` means the
        journal's bullet count (and so its XP) changed, and ``journal`` means
        bullets were edited without affecting XP.
        """
        self._listeners.append(listener)

    def _notify(self, topic: str) -> None:
        for listener in list(self._listeners):
            listener(topic)

    def setting(self, key: str, default: Any) -> Any:
        """Return a stored preference, or ``default`` if it isn't set."""
        return self._settings.get(key, default)

    def set_setting(self, key: str, value: Any) -> None:
        """Store a preference. Listeners are not called."""
        if self._settings.get(key) != value:
            self._prefs_store.set_setting(key, value)
            self._settings[key] = value

    def close(self) -> None:
        """Close the database."""
        self._db.close()

    # ----- journal -----

    def journal_on(self, day: date) -> list[JournalEntry]:
        """Return a day's bullets in order."""
        return self._journal_store.journal_on(day)

    def journal_days(self) -> set[date]:
        """Return every date that has bullets."""
        return set(self._journal_store.journal_counts())

    def journal_state(self, day: date | None = None) -> JournalState:
        """Return how the journal is doing as a task on ``day`` (default today)."""
        day = day or self.today()
        counts = self._journal_store.journal_counts()
        bullets = counts.get(day, 0)
        written = set(counts)
        earlier = run_ending(written, day - timedelta(days=1))
        streak = earlier + 1 if bullets else current_streak(written, day)
        return JournalState(
            day, bullets, journal_tier(bullets), next_journal_tier(bullets), streak,
            streak_bonus(earlier),
        )  # fmt: skip

    def add_journal_entry(self, day: date, text: str, after_id: int | None = None) -> JournalEntry:
        """Add a bullet to ``day``, straight after ``after_id`` or else first."""
        clean = clean_text(text, "A bullet", MAX_BULLET_LENGTH)
        if after_id is None:
            first = self._journal_store.first_position(day)
            position = 1.0 if first is None else first - 1.0
        else:
            after = self._journal(after_id)
            following = self._journal_store.position_after(day, after.position)
            position = (
                after.position + 1.0 if following is None else ((after.position + following) / 2)
            )
        entry = self._journal_store.insert_journal(day, clean, position)
        self._sync_journal(day)
        return entry

    def update_journal_entry(self, entry_id: int, text: str) -> None:
        """Change what a bullet says."""
        self._journal(entry_id)
        self._journal_store.update_journal(
            entry_id, clean_text(text, "A bullet", MAX_BULLET_LENGTH)
        )
        self._notify(TOPIC_JOURNAL)

    def delete_journal_entry(self, entry_id: int) -> None:
        """Remove a bullet."""
        entry = self._journal(entry_id)
        self._journal_store.delete_journal(entry_id)
        self._sync_journal(entry.day)

    def move_journal_entry(self, entry_id: int, day: date) -> None:
        """File a bullet under another date, at the end of that day."""
        entry = self._journal(entry_id)
        if entry.day == day:
            raise UserError("That bullet is already on that day.")
        last = self._journal_store.last_position(day)
        self._journal_store.move_journal(entry_id, day, 1.0 if last is None else last + 1.0)
        self._sync_journal(entry.day, notify=False)
        self._sync_journal(day)

    def journal_tiers(self) -> dict[date, Rarity]:
        """Return the tier each day's journal reached, for days with bullets."""
        tiers = {}
        for day, count in self._journal_store.journal_counts().items():
            tier = journal_tier(count)
            if tier is not None:
                tiers[day] = tier
        return tiers

    def copy_to_tasks(self, entry_id: int) -> Task:
        """Add a bullet to the catalogue as a common task, guessing its skills."""
        text = self._journal(entry_id).text
        return self.add_task(text, Rarity.COMMON, suggest_skills(text) or (Skill.WISDOM,))

    def _sync_journal(self, day: date, *, notify: bool = True) -> None:
        """Re-score a day's journal as a task after its bullets change."""
        task = self._task_store.journal_task()
        before = self._snapshot()
        state = self.journal_state(day)
        awards = dict.fromkeys(task.skills, state.reward) if state.tier else {}
        self._log_store.set_log(task.id, day, awards)
        outcome = self._outcome(before, awards, state.bonus_percent, state.tier, task)
        self.last_journal_outcome = (state, outcome)
        if notify:
            self._notify(TOPIC_JOURNAL_XP)

    def _journal(self, entry_id: int) -> JournalEntry:
        entry = self._journal_store.journal_entry(entry_id)
        if entry is None:
            raise UserError("That bullet no longer exists.")
        return entry

    # ----- tasks -----

    def _states(self) -> list[TaskState]:
        """Return every catalogue task as it stands today."""
        today = self.today()
        days = self._log_store.log_days()
        states = []
        for task in self._task_store.tasks():
            if task.kind is TaskKind.JOURNAL:
                continue
            logged = days.get(task.id, set())
            states.append(
                TaskState(
                    task=task,
                    done_today=today in logged,
                    streak=current_streak(logged, today),
                    best_streak=longest_streak(logged)[0],
                    times_logged=len(logged),
                    bonus_percent=streak_bonus(run_ending(logged, today - timedelta(days=1))),
                    last_logged=max(logged, default=None),
                    recent_count=sum(
                        1
                        for day in logged
                        if today - timedelta(days=REGULAR_WINDOW_DAYS) <= day < today
                    ),
                )
            )
        return states

    @staticmethod
    def _matches(
        state: TaskState, words: list[str], category: Category | None, rarity: Rarity | None
    ) -> bool:
        task = state.task
        if category is not None and task.category is not category:
            return False
        if rarity is not None and task.rarity is not rarity:
            return False
        if not words:
            return True
        haystack = " ".join(
            [task.title, task.category.label, task.rarity.value]
            + [f"{skill.label} {skill.short}" for skill in task.skills]
        ).casefold()
        return all(word in haystack for word in words)

    def find_tasks(
        self, query: str = "", category: Category | None = None, rarity: Rarity | None = None
    ) -> list[TaskState]:
        """Search the whole catalogue.

        Args:
            query: Words that must all appear in the title, category, rarity or skills.
            category: Only tasks in this category, if given.
            rarity: Only tasks of this rarity, if given.

        Returns:
            Matches, most-used first, then by rarity and title.
        """
        words = query.casefold().split()
        found = [state for state in self._states() if self._matches(state, words, category, rarity)]
        found.sort(
            key=lambda state: (
                -state.recent_count,
                not state.task.starred,
                state.task.rarity.rank,
                state.task.title.casefold(),
            )
        )
        return found

    def daily_tasks(
        self, query: str = "", category: Category | None = None, rarity: Rarity | None = None
    ) -> list[TaskState]:
        """Return your everyday tasks: scheduled every day, most-logged lately, then pinned.

        Weekly duties are left out (they have their own section). Topped up from
        the built-in starter set when there are fewer than eight. A search looks
        through the whole catalogue instead.
        """
        if query.strip():
            return self.find_tasks(query, category, rarity)
        states = [
            state
            for state in self._states()
            if not state.task.is_duty and self._matches(state, [], category, rarity)
        ]
        daily = [
            state
            for state in states
            if state.task.is_every_day or state.recent_count or state.task.starred
        ]
        daily.sort(
            key=lambda state: (
                not state.task.is_every_day,
                -state.recent_count,
                not state.task.starred,
                state.task.rarity.rank,
                state.task.title.casefold(),
            )
        )
        if len(daily) < REGULAR_MINIMUM:
            chosen = {state.task.id for state in daily}
            starters = {item.title.casefold() for item in CATALOGUE if item.starter}
            daily += [
                state
                for state in sorted(states, key=lambda state: state.task.rarity.rank)
                if state.task.id not in chosen and state.task.title.casefold() in starters
            ][: REGULAR_MINIMUM - len(daily)]
        return daily

    def weekly_duties(self) -> list[DutyState]:
        """Return this week's duties: today's first, then later this week, then earlier.

        A duty counts as done on a day if it was logged that day.
        """
        today = self.today()
        monday = today - timedelta(days=today.weekday())
        week = [monday + timedelta(days=offset) for offset in range(7)]
        days = self._log_store.log_days()
        duties: list[DutyState] = []
        for state in self._states():
            if not state.task.is_duty:
                continue
            logged = days.get(state.task.id, set())
            duties.extend(
                DutyState(state, day, day in logged)
                for day in week
                if state.task.weekdays & weekday_bit(day)
            )

        def order(duty: DutyState) -> tuple[int, int, str]:
            if duty.day == today:
                group = 0
            elif duty.day > today:
                group = 1
            else:
                group = 2
            return group, duty.day.toordinal(), duty.task.title.casefold()

        return sorted(duties, key=order)

    def set_task_schedule(self, task_id: int, weekdays: int) -> None:
        """Set the days a task is due: 0 for none, ``EVERY_DAY`` for daily."""
        self._change(task_id, weekdays=weekdays & EVERY_DAY)

    def challenges(self) -> list[TaskState]:
        """Return today's handful of random challenges from the rest of the catalogue.

        The set is fixed for the day (and survives logging tasks) until
        :meth:`reroll_challenges` deals a new one. Rarer tasks are more likely.
        """
        taken = {state.task.id for state in self.daily_tasks()}
        pool = [
            state
            for state in self._states()
            if state.task.id not in taken and not state.task.is_duty
        ]
        seed = f"{self.today().isoformat()}|{self._reroll_count()}"
        # Not security-sensitive: a repeatable shuffle for picking today's challenges.
        generator = random.Random(seed)  # noqa: S311
        pool.sort(key=lambda state: state.task.id)
        keyed = [
            (generator.random() ** (1 / CHALLENGE_WEIGHTS[state.task.rarity]), state)
            for state in pool
        ]
        keyed.sort(key=lambda pair: -pair[0])
        return [state for _, state in keyed[:CHALLENGE_COUNT]]

    def _reroll_count(self) -> int:
        stored = self.setting("challenges.reroll", {})
        if isinstance(stored, dict) and stored.get("day") == self.today().isoformat():
            return int(stored.get("count", 0))
        return 0

    def reroll_challenges(self) -> None:
        """Deal a new set of challenges for today."""
        self.set_setting(
            "challenges.reroll",
            {"day": self.today().isoformat(), "count": self._reroll_count() + 1},
        )
        self._notify(TOPIC_TASKS)

    def task_states(self, query: str = "") -> dict[Rarity, list[TaskState]]:
        """Return :meth:`find_tasks` results grouped by rarity."""
        grouped: dict[Rarity, list[TaskState]] = {rarity: [] for rarity in Rarity}
        for state in self.find_tasks(query):
            grouped[state.task.rarity].append(state)
        return grouped

    def catalogue_size(self) -> int:
        """Return how many tasks the catalogue holds."""
        return len(self._states())

    def today_summary(self) -> tuple[int, int]:
        """Return how many catalogue tasks were logged today, and today's total XP."""
        today = self.today()
        journal_id = self._task_store.journal_task().id
        count = sum(
            1
            for task_id, logged in self._log_store.log_days().items()
            if task_id != journal_id and today in logged
        )
        return count, self._log_store.xp_by_day().get(today, 0)

    def add_task(
        self,
        title: str,
        rarity: Rarity,
        skills: Iterable[Skill],
        category: Category | None = None,
        weekdays: int = 0,
    ) -> Task:
        """Add your own task; it is pinned to Daily tasks (or is a duty if given days)."""
        chosen = ordered_skills(skills)
        if not chosen:
            raise UserError("Pick at least one skill for this task to train.")
        clean = clean_text(title, "A task")
        if any(task.title.casefold() == clean.casefold() for task in self._task_store.tasks()):
            raise UserError("That task is already in the catalogue. Search for it instead.")
        task = self._task_store.insert_task(
            clean, rarity, chosen, category or guess_category(clean), starred=True,
            weekdays=weekdays,
        )  # fmt: skip
        self._notify(TOPIC_TASKS)
        return task

    def log_task(self, task_id: int) -> Outcome:
        """Mark a task done today and award its XP."""
        task = self._task(task_id)
        if task.kind is TaskKind.JOURNAL:
            raise UserError("The journal logs itself as you write bullets.")
        today = self.today()
        logged = self._log_store.log_days().get(task_id, set())
        if today in logged:
            raise UserError("Already logged today. It can be logged again tomorrow.")
        bonus = streak_bonus(run_ending(logged, today - timedelta(days=1)))
        before = self._snapshot()
        awards = dict.fromkeys(task.skills, with_bonus(task.rarity.xp, bonus))
        self._log_store.set_log(task_id, today, awards)
        outcome = self._outcome(before, awards, bonus, task.rarity, task)
        self._notify(TOPIC_TASKS)
        return outcome

    def undo_log(self, task_id: int) -> None:
        """Take back today's log of a task, and its XP."""
        task = self._task(task_id)
        if not self._log_store.delete_log(task.id, self.today()):
            raise UserError("That task isn't logged today.")
        self._notify(TOPIC_TASKS)

    def rename_task(self, task_id: int, title: str) -> None:
        """Change a task's title."""
        self._change(task_id, title=clean_text(title, "A task"))

    def set_task_rarity(self, task_id: int, rarity: Rarity) -> None:
        """Move a task to another rarity (it changes future XP only)."""
        self._change(task_id, rarity=rarity)

    def set_starred(self, task_id: int, starred: bool) -> None:
        """Pin a task to Daily tasks, or unpin it."""
        self._change(task_id, starred=starred)

    def set_task_category(self, task_id: int, category: Category) -> None:
        """Move a task to another category."""
        self._change(task_id, category=category)

    def set_task_skills(self, task_id: int, skills: Iterable[Skill]) -> None:
        """Change which skills a task trains (at least one)."""
        chosen = ordered_skills(skills)
        if not chosen:
            raise UserError("A task needs at least one skill.")
        self._change(task_id, skills=chosen)

    def delete_task(self, task_id: int) -> None:
        """Remove a task from the catalogue. XP it already earned is kept."""
        task = self._task(task_id)
        if task.kind is TaskKind.JOURNAL:
            raise UserError("The journal task can't be deleted.")
        self._task_store.archive_task(task_id)
        self._notify(TOPIC_TASKS)

    def _change(self, task_id: int, **changes: Any) -> None:
        task = self._task(task_id)
        for name, value in changes.items():
            setattr(task, name, value)
        self._task_store.save_task(task)
        self._notify(TOPIC_TASKS)

    def _task(self, task_id: int) -> Task:
        task = self._task_store.task(task_id)
        if task is None:
            raise UserError("That task no longer exists.")
        return task

    # ----- notes -----

    def notes(self) -> list[Note]:
        """Return every note, most recently changed first."""
        return self._note_store.notes()

    def save_note(
        self, note_id: int | None, title: str, bullets: Iterable[str], colour: NoteColour
    ) -> Note:
        """Create a note (``note_id`` is ``None``) or update an existing one."""
        clean_title, kept = clean_note(title, bullets)
        if note_id is None:
            note = self._note_store.insert_note(clean_title, kept, colour)
        else:
            if self._note_store.note(note_id) is None:
                raise UserError("That note no longer exists.")
            self._note_store.update_note(note_id, clean_title, kept, colour)
            updated = self._note_store.note(note_id)
            assert updated is not None
            note = updated
        self._notify(TOPIC_NOTES)
        return note

    def delete_note(self, note_id: int) -> None:
        """Remove a note."""
        if self._note_store.note(note_id) is None:
            raise UserError("That note no longer exists.")
        self._note_store.delete_note(note_id)
        self._notify(TOPIC_NOTES)

    def back_up(self) -> Path | None:
        """Make today's backup copy of the database if it hasn't been made yet."""
        return self._db.back_up(self.today())

    # ----- character, streaks and records -----

    def skill_progress(self) -> dict[Skill, Progress]:
        """Return each skill's level and progress."""
        return {skill: progress_for(xp) for skill, xp in self._log_store.skill_xp().items()}

    def character(self) -> Progress:
        """Return the overall character level, from all XP earned."""
        return progress_for(sum(self._log_store.skill_xp().values()), CHARACTER_XP_SCALE)

    def records(self) -> Records:
        """Work out streaks, personal bests and totals."""
        today = self.today()
        days = self._log_store.log_days()
        tasks = self._task_store.all_tasks()
        journal_id = next(
            (task_id for task_id, task in tasks.items() if task.kind is TaskKind.JOURNAL), None
        )
        active_days = set().union(*days.values()) if days else set()
        longest, longest_end = longest_streak(active_days)

        per_day: dict[date, int] = {}
        by_rarity = dict.fromkeys(Rarity, 0)
        by_category: dict[Category, int] = {}
        for task_id, logged in days.items():
            if task_id == journal_id or task_id not in tasks:
                continue
            by_rarity[tasks[task_id].rarity] += len(logged)
            category = tasks[task_id].category
            by_category[category] = by_category.get(category, 0) + len(logged)
            for day in logged:
                per_day[day] = per_day.get(day, 0) + 1
        xp_days = self._log_store.xp_by_day()
        best_xp_day = max(xp_days, key=lambda day: (xp_days[day], day), default=None)
        best_task_day = max(per_day, key=lambda day: (per_day[day], day), default=None)
        counts = self._journal_store.journal_counts()
        best_journal_day = max(counts, key=lambda day: (counts[day], day), default=None)

        live = {task.id for task in self._task_store.tasks()}
        top = sorted(
            (
                (tasks[task_id], longest_streak(logged)[0], current_streak(logged, today))
                for task_id, logged in days.items()
                if task_id in live
            ),
            key=lambda item: (-item[1], -item[2], item[0].title),
        )[:6]
        return Records(
            current_streak=current_streak(active_days, today),
            longest_streak=longest,
            longest_streak_end=longest_end,
            best_day_xp=xp_days.get(best_xp_day, 0) if best_xp_day else 0,
            best_day_xp_date=best_xp_day,
            best_day_tasks=per_day.get(best_task_day, 0) if best_task_day else 0,
            best_day_tasks_date=best_task_day,
            best_journal=counts.get(best_journal_day, 0) if best_journal_day else 0,
            best_journal_date=best_journal_day,
            total_logged=sum(by_rarity.values()),
            by_rarity=by_rarity,
            top_streaks=[item for item in top if item[1] >= 1],
            by_category=by_category,
            today_xp=xp_days.get(today, 0),
            today_tasks=per_day.get(today, 0),
            prior_best_xp=max((xp for day, xp in xp_days.items() if day < today), default=0),
            prior_best_tasks=max((n for day, n in per_day.items() if day < today), default=0),
        )

    def _snapshot(self) -> tuple[dict[Skill, Progress], Progress, Records]:
        return self.skill_progress(), self.character(), self.records()

    def _outcome(
        self,
        before: tuple[dict[Skill, Progress], Progress, Records],
        awards: dict[Skill, int],
        bonus: int,
        rarity: Rarity | None,
        task: Task,
    ) -> Outcome:
        skills_before, character_before, records_before = before
        skills_after, character_after, records_after = self._snapshot()
        return Outcome(
            awards=awards,
            bonus_percent=bonus,
            skill_level_ups=[
                (skill, skills_after[skill].level)
                for skill in Skill
                if skills_after[skill].level > skills_before[skill].level
            ],
            character_level_up=(
                character_after.level if character_after.level > character_before.level else None
            ),
            new_records=records_before.beaten_by(records_after),
            rarity=rarity,
            task=task,
        )
