"""Unit tests for Number Go Up's domain, storage, service and sound layers."""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import os
import sqlite3
import sys
import tempfile
import unittest
import wave
from datetime import date, timedelta
from pathlib import Path
from types import ModuleType
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from checks import add_default_tasks, present

from numbergoup.catalogue import CATALOGUE, JOURNAL_TASK_TITLE, catalogue_uid
from numbergoup.domain.categories import Category
from numbergoup.domain.constants import (
    BACKUPS_KEPT,
    DATABASE_NAME,
    LEGACY_JSON_NAME,
    MAX_BULLET_LENGTH,
)
from numbergoup.domain.errors import UserError
from numbergoup.domain.notes import NoteColour
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.rewards import RECORD_COIN, RECORD_XP
from numbergoup.domain.routine import QUESTIONS
from numbergoup.domain.schedule import EVERY_DAY, describe_schedule, weekday_bit
from numbergoup.domain.skills import Skill
from numbergoup.domain.streaks import current_streak, longest_streak
from numbergoup.domain.tasks import Task, TaskState
from numbergoup.games.coin import coin_for
from numbergoup.service.book import Book
from numbergoup.service.hub import TOPIC_JOURNAL_XP
from numbergoup.sound import (
    SOUND_BUILDERS,
    SOUND_VERSION,
    SoundPlayer,
    clamp_volume,
    effect_wav,
    volume_gain,
)
from numbergoup.storage.database import Database
from numbergoup.storage.legacy import adopt_legacy_database
from numbergoup.storage.tasks import TaskStore

_FIXTURES = Path(__file__).resolve().parent / "fixtures"

TODAY = date(2026, 11, 30)
YESTERDAY = TODAY - timedelta(days=1)


def load_fixture(name: str, file: str) -> ModuleType:
    """Import an old release kept in ``fixtures/`` under ``name``."""
    loader = importlib.machinery.SourceFileLoader(name, str(_FIXTURES / file))
    spec = importlib.util.spec_from_loader(name, loader)
    if spec is None:
        raise AssertionError(f"can't load {file}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    loader.exec_module(module)
    return module


class Clock:
    """A settable 'today'."""

    def __init__(self, day: date) -> None:
        self.day = day

    def __call__(self) -> date:
        return self.day


class ServiceTestCase(unittest.TestCase):
    """Gives each test a fresh database in a temporary folder."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.folder = Path(self._dir.name)
        self.path = self.folder / DATABASE_NAME
        self.clock = Clock(TODAY)
        self.book = self.open()
        add_default_tasks(self.book)

    def tearDown(self) -> None:
        self.book.close()
        self._dir.cleanup()

    def open(self) -> Book:
        self.database = Database(self.path)
        return Book(self.database, clock=self.clock)

    def reopen(self) -> Book:
        self.book.close()
        self.book = self.open()
        return self.book

    def assert_sync_ready(self) -> None:
        """Every row of an upgraded database has its uid and stamp (schema v7)."""
        connection = self.database.connection
        for table in ("tasks", "journal_entries", "logs", "notes"):
            rows = connection.execute(f"SELECT uid, stamp FROM {table}").fetchall()
            self.assertTrue(all(row[0] and row[1] for row in rows), table)
            self.assertEqual(len({row[0] for row in rows}), len(rows), table)
        self.assertFalse(connection.execute("SELECT 1 FROM settings WHERE stamp = ''").fetchone())
        bad_logs = connection.execute(
            "SELECT count(*) FROM logs l JOIN tasks t ON t.id = l.task_id"
            " WHERE l.uid != t.uid || '@' || l.day"
        ).fetchone()[0]
        self.assertEqual(bad_logs, 0)
        dishes = connection.execute(
            "SELECT uid FROM tasks WHERE title = 'Do the dishes' AND archived = 0"
        ).fetchone()
        self.assertEqual(dishes[0], catalogue_uid("Do the dishes"))

    def texts(self, day: date) -> list[str]:
        return [entry.text for entry in self.book.journal.entries_on(day)]

    def state(self, title: str) -> TaskState:
        for states in self.book.tasks.by_rarity().values():
            for state in states:
                if state.task.title == title:
                    return state
        raise AssertionError(f"no task {title!r}")

    def custom(
        self, title: str = "Walk the dogs", rarity: Rarity | None = None, *skills: Skill
    ) -> Task:
        return self.book.tasks.add(
            title, rarity or Rarity.COMMON, skills or (Skill.STRENGTH, Skill.CHARISMA)
        )


class JournalTests(ServiceTestCase):
    """Bullets filed by date."""

    def test_entries_are_stored_by_date(self) -> None:
        self.book.journal.add(TODAY, "today one")
        self.book.journal.add(YESTERDAY, "yesterday one")
        self.reopen()
        self.assertEqual(self.texts(TODAY), ["today one"])
        self.assertEqual(self.texts(YESTERDAY), ["yesterday one"])
        self.assertEqual(self.book.journal.days(), {TODAY, YESTERDAY})

    def test_enter_after_a_bullet_inserts_directly_below_it(self) -> None:
        first = self.book.journal.add(TODAY, "first")
        third = self.book.journal.add(TODAY, "third", first.id)
        self.book.journal.add(TODAY, "second", first.id)
        self.book.journal.add(TODAY, "fourth", third.id)
        self.book.journal.add(TODAY, "zeroth")
        self.assertEqual(self.texts(TODAY), ["zeroth", "first", "second", "third", "fourth"])

    def test_update_delete_move(self) -> None:
        entry = self.book.journal.add(TODAY, "draft")
        self.book.journal.update(entry.id, "final")
        self.assertEqual(self.texts(TODAY), ["final"])
        self.book.journal.move(entry.id, YESTERDAY)
        self.assertEqual(self.texts(YESTERDAY), ["final"])
        self.book.journal.delete(entry.id)
        self.assertEqual(self.texts(YESTERDAY), [])
        with self.assertRaises(UserError):
            self.book.journal.update(entry.id, "gone")


class JournalAsTaskTests(ServiceTestCase):
    """The journal is an automatic task: more bullets, rarer tier, more XP."""

    def spirit(self) -> int:
        return self.book.progress.character().total  # all of it from the journal here

    def test_tiers_rise_with_bullet_count(self) -> None:
        tiers = []
        for number in range(1, 13):
            self.book.journal.add(TODAY, f"bullet {number}")
            tiers.append(self.book.journal.state().tier)
        R = Rarity
        self.assertEqual(
            tiers, [R.COMMON] * 2 + [R.UNCOMMON] * 2 + [R.RARE] * 3 + [R.EPIC] * 4 + [R.LEGENDARY]
        )
        self.assertEqual(self.spirit(), 400)
        self.assertIsNone(self.book.journal.state().next_tier)

    def test_xp_is_replaced_not_stacked_and_removed_with_bullets(self) -> None:
        entries = [self.book.journal.add(TODAY, f"b{n}") for n in range(3)]
        self.assertEqual(self.spirit(), 25)
        self.assertEqual(self.book.journal.state().next_tier, (5, Rarity.RARE))
        self.book.journal.delete(entries[0].id)
        self.assertEqual(self.spirit(), 10)
        for entry in entries[1:]:
            self.book.journal.delete(entry.id)
        self.assertEqual(self.spirit(), 0)

    def test_journal_streak_bonus_and_outcome(self) -> None:
        topics: list[str] = []
        self.book.subscribe(topics.append)
        for back in (2, 1):
            self.book.journal.add(TODAY - timedelta(days=back), "earlier")
        self.book.journal.add(TODAY, "today")
        state = self.book.journal.state()
        self.assertEqual((state.streak, state.bonus_percent, state.reward), (3, 10, 11))
        self.assertIn(TOPIC_JOURNAL_XP, topics)
        assert self.book.journal.last_outcome is not None
        _journal_state, outcome = self.book.journal.last_outcome
        journal = TaskStore(self.database).journal_task()
        records = len(outcome.new_records)  # each paying its one-off reward
        self.assertEqual(
            (outcome.xp, outcome.coin),
            (11 + RECORD_XP * records, coin_for(journal.rarity) + RECORD_COIN * records),
        )
        self.book.journal.add(TODAY, "and more")
        _journal_state, outcome = present(self.book.journal.last_outcome)
        self.assertEqual(outcome.new_records, ["Most journal bullets in a day: 2"])
        self.assertEqual(outcome.coin, RECORD_COIN, "the day's journal was paid for already")

    def test_journal_task_cannot_be_logged_or_deleted_by_hand(self) -> None:
        task = TaskStore(self.database).journal_task()
        with self.assertRaises(UserError):
            self.book.tasks.log(task.id)
        with self.assertRaises(UserError):
            self.book.tasks.delete(task.id)

    def test_journal_counts_towards_activity_streak(self) -> None:
        self.book.journal.add(YESTERDAY, "x")
        self.book.journal.add(TODAY, "y")
        self.assertEqual(self.book.progress.records().current_streak, 2)


class CatalogueTests(ServiceTestCase):
    """The rarity catalogue, logging, streaks and XP."""

    def test_default_tasks_are_mostly_everyday_rarities(self) -> None:
        groups = self.book.tasks.by_rarity()
        for rarity in (Rarity.COMMON, Rarity.UNCOMMON, Rarity.RARE):
            self.assertGreaterEqual(len(groups[rarity]), 5, rarity)
        walk = self.state("Go for a walk")
        self.assertEqual(walk.task.rarity, Rarity.UNCOMMON)
        self.assertEqual(walk.task.skills, (Skill.STRENGTH, Skill.CONSTITUTION))
        titles = [s.task.title for states in groups.values() for s in states]
        self.assertNotIn(JOURNAL_TASK_TITLE, titles)

    def test_logging_pays_rarity_xp_and_coin_once_per_day(self) -> None:
        task = self.custom("Epic thing", Rarity.EPIC, Skill.STRENGTH, Skill.WISDOM)
        outcome = self.book.tasks.log(task.id)
        self.assertEqual((outcome.xp, outcome.coin), (150, 15), "once, however many old stats")
        self.assertTrue(outcome.celebrated)
        self.assertTrue(self.state("Epic thing").done_today)
        with self.assertRaises(UserError):
            self.book.tasks.log(task.id)
        self.assertEqual(self.book.tasks.today_summary(), (1, 150))

    def test_the_first_task_of_the_day_and_clearing_the_board_are_noticed(self) -> None:
        self.custom("Walk the dogs")
        self.custom("Water the plants")
        board = [state.task for state in self.book.tasks.daily()]
        self.assertGreaterEqual(len(board), 2)
        outcomes = [self.book.tasks.log(task.id) for task in board]
        self.assertEqual([o.first_today for o in outcomes], [True] + [False] * (len(board) - 1))
        self.assertEqual([o.board_cleared for o in outcomes], [False] * (len(board) - 1) + [True])
        self.assertTrue(outcomes[-1].celebrated)
        self.clock.day += timedelta(days=1)
        self.assertTrue(self.book.tasks.log(board[0].id).first_today, "a new day")

    def test_streaks_bonus_and_best(self) -> None:
        task = self.custom()
        rewards = []
        for offset in range(7):
            self.clock.day = TODAY + timedelta(days=offset)
            rewards.append(self.book.tasks.log(task.id).xp)
        # +10% at 3 days and +20% at 7; those days also break two records (the longest
        # streak, at a tier's days, and the most XP in a day), each paying RECORD_XP.
        record = 2 * RECORD_XP
        self.assertEqual(rewards, [10, 10, 11 + record, 11, 11, 11, 12 + record])
        self.assertEqual(self.state("Walk the dogs").streak, 7)
        self.clock.day += timedelta(days=1)
        state = self.state("Walk the dogs")
        self.assertEqual((state.streak, state.done_today, state.bonus_percent), (7, False, 20))
        self.clock.day += timedelta(days=1)
        state = self.state("Walk the dogs")
        self.assertEqual((state.streak, state.best_streak, state.times_logged), (0, 7, 7))

    def test_undo_takes_xp_back(self) -> None:
        task = self.custom()
        self.book.tasks.log(task.id)
        self.book.tasks.undo_log(task.id)
        self.assertEqual(self.book.progress.character().total, 0)
        with self.assertRaises(UserError):
            self.book.tasks.undo_log(task.id)

    def test_completed_today_lists_what_was_done_in_order(self) -> None:
        first = self.custom("Stretch", Rarity.COMMON, Skill.STRENGTH)
        second = self.custom("Read a chapter", Rarity.RARE, Skill.INTELLIGENCE)
        self.assertEqual(self.book.tasks.completed_today(), [])
        self.book.tasks.log(first.id)
        self.book.tasks.log(second.id)
        self.book.journal.add(TODAY, "a bullet")  # the journal logs itself; not listed
        done = self.book.tasks.completed_today()
        self.assertEqual([item.task.title for item in done], ["Stretch", "Read a chapter"])
        self.assertEqual([item.xp for item in done], [Rarity.COMMON.xp, Rarity.RARE.xp])
        self.assertLessEqual(done[0].logged_at, done[1].logged_at)
        self.book.tasks.undo_log(first.id)
        self.assertEqual([item.task.id for item in self.book.tasks.completed_today()], [second.id])
        self.clock.day = TODAY + timedelta(days=1)  # a new day: everything is back to do
        self.assertEqual(self.book.tasks.completed_today(), [])
        self.assertFalse(self.state("Read a chapter").done_today)

    def test_editing_and_deleting(self) -> None:
        task = self.custom("Stretch", Rarity.COMMON, Skill.STRENGTH)
        self.book.tasks.log(task.id)
        self.book.tasks.set_rarity(task.id, Rarity.RARE)
        self.book.tasks.rename(task.id, "Yoga")
        state = self.state("Yoga")
        self.assertEqual((state.task.rarity, state.task.skills), (Rarity.RARE, (Skill.STRENGTH,)))
        with self.assertRaises(UserError):
            self.book.tasks.add("No skills", Rarity.COMMON, [])
        self.book.tasks.delete(task.id)
        self.assertEqual(self.book.progress.character().total, 10)

    def test_level_ups_reported(self) -> None:
        small = self.book.tasks.log(self.custom("Small", Rarity.RARE, Skill.INTELLIGENCE).id)
        self.assertIsNone(small.character_level_up)
        big = self.book.tasks.log(self.custom("Big", Rarity.LEGENDARY, Skill.INTELLIGENCE).id)
        self.assertEqual(big.character_level_up, 2)
        self.assertTrue(big.celebrated)


class BrowseTests(ServiceTestCase):
    """Categories, rarity filters, search, regular tasks and challenges."""

    def titles(self, states: list) -> list[str]:
        return [state.task.title for state in states]

    def sweep_on_thursdays(self) -> None:
        sweep = self.book.tasks.find("Sweep the floor")[0].task
        self.book.tasks.set_schedule(sweep.id, 1 << 3)

    def test_default_tasks_suggest_some_for_every_question(self) -> None:
        self.assertEqual(self.book.tasks.catalogue_size(), len(CATALOGUE))
        self.assertGreaterEqual(len(CATALOGUE), 200, "plenty to pick from on a wide screen")
        for question in QUESTIONS:
            ideas = [item for item in CATALOGUE if item.question == question.key]
            fewer = question.key in ("monthly", "yearly")  # fewer things come round so rarely
            self.assertGreaterEqual(len(ideas), 10 if fewer else 40, question.key)
        self.assertEqual({skill for item in CATALOGUE for skill in item.skills}, set(Skill))
        titles = [item.title.casefold() for item in CATALOGUE]
        self.assertEqual(len(titles), len(set(titles)))
        self.assertTrue(any(item.starter for item in CATALOGUE))
        weekly = [item for item in CATALOGUE if item.question == "weekly"]
        self.assertTrue(all(item.weekday for item in weekly), "each has its usual day")
        monthly = [item for item in CATALOGUE if item.question == "monthly"]
        self.assertTrue(all(item.dated[0] for item in monthly), "each has its usual day")

    def test_search_and_filters(self) -> None:
        self.assertIn("Go for a walk", self.titles(self.book.tasks.find("walk go")))
        housework = self.book.tasks.find("housework")
        self.assertGreaterEqual(len(housework), 10)
        rare = self.book.tasks.find(rarity=Rarity.RARE, category=Category.SELF_CARE)
        self.assertTrue(rare)
        self.assertTrue(all(s.task.rarity is Rarity.RARE for s in rare))
        self.assertIn("Go for a run", self.titles(self.book.tasks.find("rare run")))
        self.assertEqual(self.book.tasks.find("might"), [], "stats are no longer searched")
        self.assertEqual(self.book.tasks.find("zzzz nothing"), [])

    def test_daily_tasks_put_frequent_ones_first_then_pinned(self) -> None:
        regular = self.titles(self.book.tasks.daily())
        self.assertIn("Go for a walk", regular)  # a starter, pinned
        fridge = self.book.tasks.find("Clean out the fridge")[0].task
        for back in (3, 2, 1):
            self.clock.day = TODAY - timedelta(days=back)
            self.book.tasks.log(fridge.id)
        self.clock.day = TODAY
        self.assertEqual(self.titles(self.book.tasks.daily())[0], "Clean out the fridge")
        filtered = self.book.tasks.daily(rarity=Rarity.RARE)
        self.assertTrue(all(s.task.rarity is Rarity.RARE for s in filtered))

    def test_daily_tasks_are_only_the_ones_you_chose(self) -> None:
        for state in self.book.tasks.daily():
            self.book.tasks.set_starred(state.task.id, False)
        self.assertEqual(self.book.tasks.daily(), [])

    def test_challenges_are_four_random_picks_stable_for_the_day(self) -> None:
        first = self.titles(self.book.challenges.today())
        self.assertEqual(len(first), 4)
        self.assertEqual(first, self.titles(self.book.challenges.today()))
        daily = set(self.titles(self.book.tasks.daily()))
        self.assertFalse(daily & set(first))
        done = self.book.challenges.today()[0].task
        self.book.tasks.log(done.id)
        after = self.book.challenges.today()
        self.assertEqual(self.titles(after), first)
        self.assertTrue(after[0].done_today)
        self.book.challenges.reroll()
        self.assertNotEqual(self.titles(self.book.challenges.today()), first)
        self.clock.day = TODAY + timedelta(days=1)
        self.assertNotEqual(self.titles(self.book.challenges.today()), first)

    def test_weekly_duties_by_day(self) -> None:
        # TODAY (30 Nov 2026) is a Monday. Sweep the floor is on Thursdays.
        self.assertEqual(TODAY.weekday(), 0)
        self.sweep_on_thursdays()
        duties = self.book.tasks.weekly_duties()
        self.assertEqual([(d.task.title, d.day) for d in duties],
                         [("Sweep the floor", TODAY + timedelta(days=3))])  # fmt: skip
        bins = self.book.tasks.find("Take out the bins")[0].task
        self.book.tasks.set_schedule(bins.id, weekday_bit(TODAY) | weekday_bit(YESTERDAY))
        duties = self.book.tasks.weekly_duties()
        self.assertEqual(
            [(d.task.title, d.day.weekday()) for d in duties],
            [("Take out the bins", 0), ("Sweep the floor", 3), ("Take out the bins", 6)],
        )
        self.book.tasks.log(bins.id)
        self.assertTrue(self.book.tasks.weekly_duties()[0].done)
        self.assertNotIn("Take out the bins", self.titles(self.book.tasks.daily()))
        self.assertNotIn("Take out the bins", self.titles(self.book.challenges.today()))
        self.clock.day = TODAY + timedelta(days=4)
        later = self.book.tasks.weekly_duties()
        waiting = [d for d in later if not d.done]
        self.assertEqual((waiting[0].task.title, waiting[0].day.weekday()), ("Sweep the floor", 3))
        self.assertIn(TODAY + timedelta(days=6), [d.day for d in later])
        self.assertEqual([d.done for d in later if d.day.weekday() == 0], [True])

    def test_every_day_schedule_goes_first_in_daily(self) -> None:
        self.sweep_on_thursdays()
        stretch = self.book.tasks.find("Stretch for ten minutes")[0].task
        self.book.tasks.set_schedule(stretch.id, EVERY_DAY)
        self.assertEqual(self.titles(self.book.tasks.daily())[0], "Stretch for ten minutes")
        self.assertEqual(self.book.tasks.weekly_duties()[0].task.title, "Sweep the floor")
        self.assertEqual(describe_schedule(EVERY_DAY), "Every day")
        self.assertEqual(describe_schedule(0b0010101), "Mon, Wed & Fri")

    def test_own_tasks_are_pinned_categorised_and_unique(self) -> None:
        task = self.book.tasks.add("Groom the cat", Rarity.COMMON, [Skill.DEXTERITY])
        self.assertTrue(task.starred)
        self.assertEqual(task.category, Category.PETS)
        self.assertIn("Groom the cat", self.titles(self.book.tasks.daily()))
        with self.assertRaises(UserError):
            self.book.tasks.add("make the BED", Rarity.COMMON, [Skill.STRENGTH])
        with self.assertRaises(UserError):
            self.book.tasks.add("x" * 500, Rarity.COMMON, [Skill.STRENGTH])
        self.book.tasks.set_category(task.id, Category.SELF_CARE)
        self.assertIn(
            "Groom the cat", self.titles(self.book.tasks.find(category=Category.SELF_CARE))
        )

    def test_records_tally_by_category(self) -> None:
        pets = self.book.tasks.find("Feed the pets")[0].task
        self.book.tasks.log(pets.id)
        self.assertEqual(self.book.progress.records().by_category, {Category.PETS: 1})


class NotesTests(ServiceTestCase):
    """Post-it notes."""

    def test_save_update_list_delete(self) -> None:
        note = self.book.notes.save(None, "  Shopping ", ["eggs", "", "  milk  "], NoteColour.PINK)
        self.assertEqual(
            (note.title, note.bullets, note.colour),
            ("Shopping", ("eggs", "milk"), NoteColour.PINK),
        )
        second = self.book.notes.save(None, "", ["just a bullet"], NoteColour.BLUE)
        self.assertEqual(second.heading, "just a bullet")
        self.book.notes.save(note.id, "Shopping", ["eggs", "milk", "bread"], NoteColour.BLUE)
        self.reopen()
        notes = self.book.notes.all()
        self.assertEqual([n.heading for n in notes], ["Shopping", "just a bullet"])
        self.assertEqual(notes[0].bullets, ("eggs", "milk", "bread"))
        self.book.notes.delete(second.id)
        self.assertEqual(len(self.book.notes.all()), 1)

    def test_notes_validation(self) -> None:
        with self.assertRaises(UserError):
            self.book.notes.save(None, "", ["", "  "], NoteColour.BLUE)
        with self.assertRaises(UserError):
            self.book.notes.save(None, "", ["x" * (MAX_BULLET_LENGTH + 1)], NoteColour.BLUE)
        with self.assertRaises(UserError):
            self.book.notes.save(999, "t", ["b"], NoteColour.BLUE)


class RecordsTests(ServiceTestCase):
    """Personal bests and streaks across everything."""

    def test_records_and_new_record_detection(self) -> None:
        a = self.custom("A", Rarity.COMMON, Skill.STRENGTH)
        b = self.custom("B", Rarity.UNCOMMON, Skill.WISDOM)
        self.clock.day = TODAY - timedelta(days=3)
        first = self.book.tasks.log(a.id)
        self.assertEqual(first.new_records, [])
        self.clock.day = TODAY - timedelta(days=2)
        self.book.tasks.log(a.id)
        self.clock.day = TODAY
        self.book.tasks.log(a.id)
        outcome = self.book.tasks.log(b.id)
        self.assertIn("Most XP in a day: 35", outcome.new_records)
        self.assertIn("Most tasks in a day: 2", outcome.new_records)
        c = self.custom("C", Rarity.COMMON, Skill.DEXTERITY)
        self.assertEqual(self.book.tasks.log(c.id).new_records, [])  # already today's record
        records = self.book.progress.records()
        self.assertEqual((records.current_streak, records.longest_streak), (1, 2))
        self.assertEqual((records.best_day_tasks, records.best_day_tasks_date), (3, TODAY))
        self.assertEqual(records.total_logged, 5)
        self.assertEqual(records.by_rarity[Rarity.UNCOMMON], 1)
        self.assertEqual(records.top_streaks[0][0].title, "A")
        self.assertEqual(records.top_streaks[0][1:], (2, 1))

    def test_streak_helpers(self) -> None:
        days = {date(2026, 1, d) for d in (1, 2, 3, 5, 6)}
        self.assertEqual(longest_streak(days), (3, date(2026, 1, 3)))
        self.assertEqual(current_streak(days, date(2026, 1, 7)), 2)
        self.assertEqual(current_streak(days, date(2026, 1, 6)), 2)
        self.assertEqual(current_streak(days, date(2026, 1, 8)), 0)


class StorageTests(ServiceTestCase):
    """The database file, upgrades and sounds."""

    def test_settings_round_trip(self) -> None:
        self.book.set_setting("theme", "dark")
        self.reopen()
        self.assertEqual(self.book.setting("theme", "light"), "dark")

    def test_schema_rejects_bad_values(self) -> None:
        connection = sqlite3.connect(self.path)
        # The stamping triggers call these; the app registers the real ones.
        connection.create_function("ngu_uid", 0, lambda: "uid")
        connection.create_function("ngu_stamp", 0, lambda: "stamp")
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    "INSERT INTO tasks (title, rarity, skills, created_at)"
                    " VALUES ('x', 'mythic', 'strength', '2026-01-01T00:00:00')"
                )
        finally:
            connection.close()

    def test_unreadable_database_is_kept_and_replaced(self) -> None:
        self.book.close()
        self.path.write_bytes(b"this is not a database" * 100)
        self.book = self.open()
        self.assertIsNotNone(self.book.notice)
        self.assertEqual(len(list(self.folder.glob("numbergoup.unreadable-*.db"))), 1)

    def make_v2(self) -> None:
        self.book.close()
        self.path.unlink()
        connection = sqlite3.connect(self.path)
        connection.executescript("""
            CREATE TABLE journal_entries (id INTEGER PRIMARY KEY AUTOINCREMENT, entry_date TEXT NOT NULL,
                position REAL NOT NULL, text TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
            CREATE TABLE quests (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, cadence TEXT NOT NULL,
                skills TEXT NOT NULL, priority TEXT NOT NULL DEFAULT 'medium', status TEXT NOT NULL DEFAULT 'todo',
                due_date TEXT, created_at TEXT NOT NULL, archived INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE completions (id INTEGER PRIMARY KEY AUTOINCREMENT, quest_id INTEGER NOT NULL,
                period TEXT NOT NULL, completed_at TEXT NOT NULL, UNIQUE (quest_id, period));
            CREATE TABLE xp_awards (id INTEGER PRIMARY KEY AUTOINCREMENT, completion_id INTEGER NOT NULL,
                skill TEXT NOT NULL, amount INTEGER NOT NULL);
            CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            INSERT INTO journal_entries VALUES (1, '2026-11-28', 1, 'a', '2026-11-28T09:00:00', '2026-11-28T09:00:00');
            INSERT INTO journal_entries VALUES (2, '2026-11-28', 2, 'b', '2026-11-28T09:00:00', '2026-11-28T09:00:00');
            INSERT INTO journal_entries VALUES (3, '2026-11-28', 3, 'c', '2026-11-28T09:00:00', '2026-11-28T09:00:00');
            INSERT INTO quests VALUES (1, 'Take the dogs to the park', 'daily', 'strength,charisma', 'medium', 'todo', NULL, '2026-11-26T09:00:00', 0);
            INSERT INTO quests VALUES (2, 'Write in the journal', 'daily', 'wisdom', 'medium', 'todo', NULL, '2026-11-26T09:00:00', 0);
            INSERT INTO quests VALUES (3, 'Plan next week', 'weekly', 'wisdom', 'medium', 'todo', NULL, '2026-11-26T09:00:00', 0);
            INSERT INTO quests VALUES (4, 'Renew domain', 'once', 'wisdom', 'high', 'todo', NULL, '2026-11-26T09:00:00', 0);
            INSERT INTO quests VALUES (5, 'Old one-off', 'once', 'wisdom', 'low', 'todo', NULL, '2026-11-26T09:00:00', 0);
            INSERT INTO completions VALUES (1, 1, '2026-11-28', '2026-11-28T08:00:00');
            INSERT INTO completions VALUES (2, 1, '2026-11-29', '2026-11-29T08:00:00');
            INSERT INTO completions VALUES (3, 3, '2026-W48', '2026-11-27T08:00:00');
            INSERT INTO completions VALUES (4, 5, 'once', '2026-11-27T08:00:00');
            INSERT INTO xp_awards VALUES (1, 1, 'strength', 10), (2, 1, 'charisma', 10),
                (3, 2, 'strength', 11), (4, 2, 'charisma', 11), (5, 3, 'wisdom', 35), (6, 4, 'wisdom', 15);
            PRAGMA user_version = 2;
        """)  # fmt: skip  # noqa: E501 - an old schema, verbatim
        connection.close()

    def test_upgrade_from_quests_keeps_history_and_xp(self) -> None:
        self.make_v2()
        self.book = self.open()
        xp = 10 + 10 + 11 + 11 + 35 + 15 + 25  # + the journal on the 28th (3 bullets)
        self.assertEqual(self.book.progress.character().total, xp)
        dogs = self.state("Take the dogs to the park")
        self.assertEqual((dogs.task.rarity, dogs.streak, dogs.best_streak), (Rarity.COMMON, 2, 2))
        self.assertEqual(self.state("Plan next week").task.rarity, Rarity.UNCOMMON)
        self.assertEqual(self.state("Renew domain").task.rarity, Rarity.RARE)
        titles = [s.task.title for states in self.book.tasks.by_rarity().values() for s in states]
        self.assertNotIn("Write in the journal", titles)
        self.assertNotIn("Old one-off", titles)
        self.assertEqual(titles.count("Take the dogs to the park"), 1)
        self.assertGreater(len(titles), 40)
        self.assertEqual(self.book.journal.state(date(2026, 11, 28)).tier, Rarity.UNCOMMON)
        self.assert_sync_ready()

    def test_upgrade_from_version_three_keeps_everything_visible(self) -> None:
        self.book.close()
        self.path.unlink()
        old = load_fixture("daybook_v5", "Daybook-v5.pyw")
        old_book = old.Daybook(old.Database(self.path), clock=self.clock)
        mine = old_book.add_task(
            "Tidy the desk and workspace", old.Rarity.COMMON, [old.Skill.DEXTERITY]
        )
        old_book.log_task(mine.id)
        old_book.add_journal_entry(TODAY, "kept")
        before_xp = old_book.character().total
        old_titles = {s.task.title for states in old_book.task_states().values() for s in states}
        old_book.close()

        self.book = self.open()
        self.assertEqual(self.book.progress.character().total, before_xp)
        self.assertEqual(self.texts(TODAY), ["kept"])
        pinned = {s.task.title for s in self.book.tasks.find() if s.task.starred}
        self.assertEqual(pinned, old_titles)
        desk = self.book.tasks.find("Tidy the desk and workspace")[0]
        self.assertEqual((desk.task.category, desk.done_today), (Category.HOUSEWORK, True))
        self.assertTrue(self.book.routine.has("Do the dishes"), "it got the default tasks")
        self.assert_sync_ready()

    def test_upgrade_from_the_current_daybook_release(self) -> None:
        self.book.close()
        self.path.unlink()
        old = load_fixture("daybook_v6", "Daybook-v6.pyw")
        old_path = self.folder / "Daybook" / "daybook.db"
        old_path.parent.mkdir()
        old_book = old.Daybook(old.Database(old_path), clock=self.clock)
        dogs = old_book.find_tasks("Take the dogs to the park")[0].task
        self.clock.day = YESTERDAY
        old_book.log_task(dogs.id)
        self.clock.day = TODAY
        sourdough = old_book.find_tasks("Bake sourdough")[0].task
        old_book.set_starred(sourdough.id, True)
        old_book.add_journal_entry(TODAY, "kept")
        xp = old_book.character().total
        old_book.close()

        adopt_legacy_database(self.path, [old_path])
        self.book = self.open()
        self.assertEqual(self.book.progress.character().total, xp)
        self.assertEqual(self.texts(TODAY), ["kept"])
        regular = [s.task.title for s in self.book.tasks.daily()]
        self.assertEqual(regular[0], "Take the dogs to the park")
        self.assertIn("Bake sourdough", regular)
        self.assertEqual(self.book.tasks.find("Take the dogs to the park")[0].streak, 1)
        self.book.notes.save(None, "works", ["yes"], NoteColour.GREEN)
        self.assertEqual(len(self.book.notes.all()), 1)

    def test_upgrade_from_number_go_up_one(self) -> None:
        self.book.close()
        self.path.unlink()
        old = load_fixture("ngu_v1", "NumberGoUp-v1.pyw")
        old_book = old.Book(old.Database(self.path), clock=self.clock)
        old_book.save_note(None, "gold", ["was yellow"], old.NoteColour.YELLOW)
        old_book.log_task(old_book.find_tasks("Do the dishes")[0].task.id)
        xp = old_book.character().total
        old_book.close()
        self.book = self.open()
        self.assertEqual(self.book.notes.all()[0].colour, NoteColour.BLUE)
        self.assertEqual(self.book.progress.character().total, xp)
        sweep = self.book.tasks.find("Sweep the floor")[0].task
        self.assertEqual(describe_schedule(sweep.weekdays), "Thu")
        self.assert_sync_ready()

    def test_upgrade_from_first_database_version(self) -> None:
        self.book.close()
        self.path.unlink()
        connection = sqlite3.connect(self.path)
        connection.executescript("""
            CREATE TABLE journal_entries (id INTEGER PRIMARY KEY AUTOINCREMENT, entry_date TEXT NOT NULL,
                position REAL NOT NULL, text TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
            CREATE TABLE tasks (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, priority TEXT NOT NULL,
                status TEXT NOT NULL, due_date TEXT, created_at TEXT NOT NULL);
            CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            INSERT INTO tasks VALUES (1, 'Email the client', 'high', 'blocked', NULL, '2026-11-26T09:00:00');
            INSERT INTO tasks VALUES (2, 'Finished thing', 'low', 'done', NULL, '2026-11-26T09:00:00');
            PRAGMA user_version = 1;
        """)  # fmt: skip  # noqa: E501 - an old schema, verbatim
        connection.close()
        self.book = self.open()
        email = self.state("Email the client")
        self.assertEqual((email.task.rarity, email.task.skills), (Rarity.RARE, (Skill.CHARISMA,)))
        with self.assertRaises(AssertionError):
            self.state("Finished thing")

    def test_imports_earlier_json_data(self) -> None:
        self.book.close()
        self.path.unlink()
        legacy = {
            "settings": {"theme": "dark"},
            "entries": [{"id": 1, "day": "2026-11-30", "kind": "task", "text": "kept",
                         "status": "open"}],
            "tasks": [{"id": 4, "title": "Task A", "priority": "high", "status": "blocked",
                       "due": None, "created": "2026-11-26T10:00:00"}],
        }  # fmt: skip
        (self.folder / LEGACY_JSON_NAME).write_text(json.dumps(legacy), encoding="utf-8")
        self.book = self.open()
        self.assertEqual(self.texts(TODAY), ["kept"])
        self.assertEqual(self.state("Task A").task.rarity, Rarity.RARE)
        self.assertEqual(self.book.journal.state().tier, Rarity.COMMON)
        self.assertEqual(self.book.setting("theme", "light"), "dark")

    def test_journal_tiers_for_calendar(self) -> None:
        for n in range(5):
            self.book.journal.add(YESTERDAY, f"b{n}")
        self.book.journal.add(TODAY, "one")
        self.assertEqual(self.book.journal.tiers(), {YESTERDAY: Rarity.RARE, TODAY: Rarity.COMMON})

    def test_daily_backups_keep_the_last_seven(self) -> None:
        self.book.journal.add(TODAY, "backed up")
        for offset in range(10):
            self.clock.day = TODAY + timedelta(days=offset)
            self.assertIsNotNone(self.book.back_up())
        self.assertIsNone(self.book.back_up())
        backups = sorted((self.folder / "backups").glob("*.db"))
        self.assertEqual(len(backups), BACKUPS_KEPT)
        copy = sqlite3.connect(backups[-1])
        self.assertEqual(
            copy.execute("SELECT text FROM journal_entries").fetchone()[0], "backed up"
        )
        copy.close()

    def test_adopts_the_old_daybook_database_without_touching_it(self) -> None:
        self.book.journal.add(TODAY, "from daybook")
        self.book.close()
        old = self.folder / "old" / "daybook.db"
        old.parent.mkdir()
        self.path.replace(old)
        new = self.folder / "new" / DATABASE_NAME
        self.assertEqual(adopt_legacy_database(new, [self.folder / "missing.db", old]), old)
        self.assertTrue(old.exists())
        self.assertIsNone(adopt_legacy_database(new, [old]))
        self.path = new
        self.book = self.open()
        self.assertEqual(self.texts(TODAY), ["from daybook"])

    def test_sound_files_are_valid_wavs(self) -> None:
        player = SoundPlayer(self.folder / "sounds")
        for name in SOUND_BUILDERS:
            path = self.folder / "sounds" / f"{name}-v{SOUND_VERSION}.wav"
            with wave.open(str(path)) as stream:
                seconds = stream.getnframes() / stream.getframerate()
                self.assertTrue(0.15 < seconds < 3.0, (name, seconds))
        player.play("complete")

    def test_each_effect_is_made_once_for_every_folder(self) -> None:
        effect_wav.cache_clear()
        counted = mock.Mock(wraps=SOUND_BUILDERS["complete"])
        with mock.patch.dict(SOUND_BUILDERS, {"complete": counted}):
            SoundPlayer(self.folder / "one")
            SoundPlayer(self.folder / "two")
        effect_wav.cache_clear()  # later tests make the real one again
        self.assertEqual(counted.call_count, 1)
        name = f"complete-v{SOUND_VERSION}.wav"
        first = (self.folder / "one" / name).read_bytes()
        self.assertEqual(first, (self.folder / "two" / name).read_bytes())

    def test_nothing_plays_while_silenced(self) -> None:
        player = SoundPlayer(self.folder / "sounds")
        with mock.patch("numbergoup.sound.subprocess.Popen") as popen:
            if sys.platform == "win32":
                with mock.patch("numbergoup.sound.winsound.PlaySound") as play:
                    player.play("complete")
                play.assert_not_called()
            else:
                player.play("complete")
            popen.assert_not_called()

    def test_volume_is_clamped_to_steps(self) -> None:
        for given, expected in [
            (100, 100), (0, 0), (52, 50), (53, 55), (-10, 0), (250, 100),
            ("40", 40), (None, 100), ("loud", 100), (float("nan"), 100),
        ]:  # fmt: skip
            with self.subTest(given=given):
                self.assertEqual(clamp_volume(given), expected)
        self.assertEqual(volume_gain(100), 1.0)
        self.assertEqual(volume_gain(0), 0.0)
        self.assertAlmostEqual(volume_gain(50), 0.25)

    def test_quieter_volumes_play_scaled_copies(self) -> None:
        folder = self.folder / "sounds"
        player = SoundPlayer(folder, volume=100)
        base = folder / f"complete-v{SOUND_VERSION}.wav"
        self.assertEqual(player.path_for("complete"), base)

        def peak(path: Path) -> int:
            with wave.open(str(path)) as stream:
                frames = stream.readframes(stream.getnframes())
            return max(abs(int.from_bytes(frames[i : i + 2], "little", signed=True))
                       for i in range(0, len(frames), 2))  # fmt: skip

        player.volume = 50
        half = player.path_for("complete")
        assert half is not None
        self.assertNotEqual(half, base)
        self.assertAlmostEqual(peak(half) / peak(base), 0.25, places=2)
        player.volume = 20
        fifth = player.path_for("complete")
        assert fifth is not None
        self.assertFalse(half.exists(), "copies for an old volume are tidied away")
        self.assertAlmostEqual(peak(fifth) / peak(base), 0.04, places=2)
        player.volume = 0
        player.play("complete")  # silent: plays nothing, doesn't fail
        self.assertEqual(SoundPlayer(folder, volume="oops").volume, 100)


if __name__ == "__main__":
    unittest.main()
