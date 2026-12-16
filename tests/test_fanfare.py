"""Tests for the fanfare: streaks reaching a mark, totals going up, more records broken."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing

from checks import import_quest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.domain.milestones import (
    Milestone,
    Size,
    count_milestone,
    crossed,
    streak_milestone,
)
from numbergoup.domain.progress import Outcome
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.schedule import weekday_bit
from numbergoup.domain.skills import Skill
from numbergoup.service.book import Book
from numbergoup.storage.database import Database
from numbergoup.wording.moments import Coins, Showing, moment_of

THURSDAY = date(2026, 12, 10)


def texts(outcome: Outcome) -> list[str]:
    return [milestone.text for milestone in outcome.milestones]


class MilestoneTests(unittest.TestCase):
    def test_the_highest_mark_crossed(self) -> None:
        self.assertEqual(crossed(9, 10, (10, 25)), 10)
        self.assertEqual(crossed(9, 30, (10, 25)), 25, "a jump says the highest")
        self.assertIsNone(crossed(10, 11, (10, 25)), "only on the way past")
        self.assertIsNone(crossed(11, 10, (10, 25)), "never going down")

    def test_streaks(self) -> None:
        begun = streak_milestone("Day streak", 1, 2)
        self.assertEqual(
            begun,
            Milestone("Day streak: a streak begins, 2 days running", Size.SMALL, streak=True),
        )
        self.assertIsNone(streak_milestone("Run", 1, 2, begins=False))
        self.assertEqual(
            streak_milestone("Run", 6, 7),
            Milestone("Run: 7 days running", Size.SMALL, streak=True),
        )
        self.assertIsNone(streak_milestone("Run", 7, 8))
        self.assertEqual(streak_milestone("Run", 29, 30).size, Size.BIG)  # type: ignore[union-attr]
        self.assertEqual(streak_milestone("Run", 364, 365).size, Size.HUGE)  # type: ignore[union-attr]
        weeks = streak_milestone("Mow", 3, 4, weeks=True)
        self.assertEqual(weeks.text if weeks else None, "Mow: 4 weeks running")

    def test_totals(self) -> None:
        self.assertEqual(
            count_milestone("tasks done", 9, 10), Milestone("10 tasks done", Size.SMALL)
        )
        self.assertEqual(
            count_milestone("words written", 990, 1_004),
            Milestone("1,000 words written", Size.BIG),
        )
        self.assertEqual(
            count_milestone("words", 99_999, 100_000).size,  # type: ignore[union-attr]
            Size.HUGE,
        )
        self.assertIsNone(count_milestone("tasks done", 10, 11))


class MomentTests(unittest.TestCase):
    def outcome(self, *milestones: Milestone) -> Outcome:
        return Outcome(0, 0, 0, None, [], milestones=milestones)

    def test_a_small_milestone_pops_up_with_more_coins(self) -> None:
        moment = moment_of(
            self.outcome(
                Milestone("Day streak: 7 days running", Size.SMALL, True),
                Milestone("100 tasks done", Size.SMALL),
            )
        )
        self.assertEqual(moment.showing, Showing.BRIEF)
        self.assertEqual(moment.headings, ("STREAK", "NUMBER GO UP"))
        self.assertEqual(moment.lines, ("Day streak: 7 days running", "100 tasks done"))
        self.assertEqual(moment.coins, Coins.MANY)
        self.assertTrue(self.outcome(Milestone("x", Size.SMALL)).celebrated)

    def test_bigger_ones_shower_coins_and_the_biggest_stay(self) -> None:
        big = moment_of(self.outcome(Milestone("1,000 tasks done", Size.BIG)))
        self.assertEqual((big.showing, big.coins), (Showing.BRIEF, Coins.SHOWER))
        huge = moment_of(self.outcome(Milestone("Day streak: 365 days running", Size.HUGE, True)))
        self.assertEqual((huge.showing, huge.coins), (Showing.LASTING, Coins.SHOWER))


class BookFanfareTests(unittest.TestCase):
    """What doing things in a profile is celebrated for."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.database = Database(Path(self._dir.name) / "book.db")
        self.addCleanup(self.database.close)
        self.day = THURSDAY
        self.book = Book(self.database, clock=lambda: self.day)

    def add(self, title: str, weekdays: int = 0) -> int:
        return self.book.tasks.add(title, Rarity.COMMON, (Skill.STRENGTH,), weekdays=weekdays).id

    def test_a_day_streak_begins_and_a_task_s_own_streak_reaches_a_mark(self) -> None:
        stretch = self.add("Stretch")
        self.assertEqual(texts(self.book.tasks.log(stretch)), [])
        self.day += timedelta(days=1)
        self.assertEqual(
            texts(self.book.tasks.log(stretch)), ["Day streak: a streak begins, 2 days running"]
        )
        self.day += timedelta(days=1)
        self.assertEqual(
            texts(self.book.tasks.log(stretch)),
            ["Day streak: 3 days running", "Stretch: 3 days running"],
        )
        other = self.add("Read")
        self.assertEqual(texts(self.book.tasks.log(other)), [], "once a day")

    def test_a_weekly_duty_counts_weeks(self) -> None:
        mow = self.add("Mow the lawn", weekday_bit(THURSDAY))
        self.book.tasks.log(mow)
        self.day += timedelta(weeks=1)
        found = texts(self.book.tasks.log(mow))
        self.assertIn("Mow the lawn: a streak begins, 2 weeks running", found)

    def test_ten_tasks_done(self) -> None:
        ids = [self.add(f"Task {n}") for n in range(10)]
        for task_id in ids[:9]:
            self.book.tasks.log(task_id)
        self.assertEqual(texts(self.book.tasks.log(ids[9])), ["10 tasks done"])

    def test_the_journal_s_streak_words_bullets_and_best_day(self) -> None:
        self.book.journal.add(self.day, "one two three")
        self.book.journal.add(self.day, "four five")
        self.day += timedelta(days=1)
        self.book.journal.add(self.day, "six seven eight")
        latest = self.book.journal.last_outcome
        assert latest is not None
        self.assertIn("Journal streak: a streak begins, 2 days running", texts(latest[1]))
        self.book.journal.add(self.day, "nine ten")
        _state, outcome = self.book.journal.last_outcome or (None, None)
        assert outcome is not None
        self.assertIn("10 words written", texts(outcome))
        self.book.journal.add(self.day, "eleven")
        _state, outcome = self.book.journal.last_outcome or (None, None)
        assert outcome is not None
        self.assertEqual(outcome.new_records, ["Most journal bullets in a day: 3"])
        self.assertNotIn("10 words written", texts(outcome), "that mark was passed already")

    def test_ten_journal_bullets(self) -> None:
        for n in range(9):
            self.book.journal.add(self.day - timedelta(days=n + 1), "a")
        self.book.journal.add(self.day, "b")
        _state, outcome = self.book.journal.last_outcome or (None, None)
        assert outcome is not None
        self.assertIn("10 journal bullets written", texts(outcome))

    def test_quest_steps_milestones_and_records(self) -> None:
        steps = "\n".join(f"- [ ] Step {n}" for n in range(12))
        state = import_quest(self.book.quest_board, f"# Long road\n\n{steps}\n")
        ids = [step.id for step in state.steps]
        self.book.quest_board.tick(ids[0])
        self.day += timedelta(days=1)
        outcome = self.book.quest_board.tick(ids[1])
        self.assertIn("Quest streak: a streak begins, 2 days running", texts(outcome))
        outcome = self.book.quest_board.tick(ids[2])
        self.assertEqual(outcome.new_records, ["Most quest steps in a day: 2"])
        for step_id in ids[3:9]:
            self.book.quest_board.tick(step_id)
        self.assertIn("10 quest steps done", texts(self.book.quest_board.tick(ids[9])))

    def test_the_desktop_celebrates_a_journal_milestone_once(self) -> None:
        try:
            from numbergoup.ui_qt.main_window.days import JournalTierWatch
        except ImportError:  # (no Qt here)
            self.skipTest("PySide6 isn't installed")
        watch = JournalTierWatch(self.book)
        self.book.journal.add(self.day, "one two three four five six seven eight nine")
        found = watch.rose()
        self.assertIsNotNone(found, "the journal's first tier")
        self.assertIsNone(watch.rose(), "once")
        self.book.journal.add(self.day, "ten")
        found = watch.rose()
        assert found is not None
        self.assertIn("10 words written", texts(found[1]))
        self.assertFalse(watch.tier_rose, "a milestone, not the tier")
        self.assertIsNone(watch.rose(), "once")


if __name__ == "__main__":
    unittest.main()
