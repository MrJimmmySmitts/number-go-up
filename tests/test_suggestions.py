"""Tests for the suggestions once the dailies are done, and for duties done late."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.catalogue import CATALOGUE
from numbergoup.domain.constants import DATABASE_NAME
from numbergoup.domain.errors import UserError
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.routine import SCHEDULED, question
from numbergoup.domain.schedule import covered, weekday_bit
from numbergoup.domain.settings import SUGGESTION_REROLL, is_shared
from numbergoup.domain.skills import DEFAULT_SKILL
from numbergoup.pocket.board import board_of, duty_marks
from numbergoup.pocket.words import idea_line
from numbergoup.service.book import Book
from numbergoup.service.suggestions import SUGGESTION_COUNT
from numbergoup.storage.database import Database
from numbergoup.wording.coin import coin_text

WEDNESDAY = date(2026, 12, 2)
MONDAY = WEDNESDAY - timedelta(days=2)
FRIDAY = WEDNESDAY + timedelta(days=2)


class BookCase(unittest.TestCase):
    """A fresh profile whose clock reads ``self.day`` (a Wednesday to begin with)."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.day = WEDNESDAY
        self.book = Book(Database(Path(self._dir.name) / DATABASE_NAME), clock=lambda: self.day)
        self.addCleanup(self.book.close)


class SuggestionTests(BookCase):
    def test_a_handful_of_everyday_defaults_you_do_not_have(self) -> None:
        first = CATALOGUE[0]
        self.book.routine.adopt(first.title)
        shown = self.book.suggestions.today()
        self.assertEqual(len(shown), SUGGESTION_COUNT)
        self.assertNotIn(first, shown, "not one you have")
        self.assertEqual(shown, self.book.suggestions.today(), "the same all day")

    def test_weekly_monthly_and_yearly_defaults_are_never_suggested(self) -> None:
        for _ in range(40):  # enough deals to have met any that slipped in
            for item in self.book.suggestions.today():
                self.assertNotIn(question(item.question).plan, SCHEDULED, item.title)
                self.assertEqual((item.weekday, item.dated), (0, (0, 0)), item.title)
            self.book.suggestions.reroll()

    def test_another_day_and_other_ideas_deal_others(self) -> None:
        shown = self.book.suggestions.today()
        self.book.suggestions.reroll()
        rerolled = self.book.suggestions.today()
        self.assertNotEqual(shown, rerolled)
        self.day += timedelta(days=1)
        self.assertNotEqual(rerolled, self.book.suggestions.today())
        self.assertTrue(is_shared(SUGGESTION_REROLL), "both devices deal the same")

    def test_a_damaged_or_hostile_reroll_count_is_ignored(self) -> None:
        shown = self.book.suggestions.today()
        today = WEDNESDAY.isoformat()
        for stored in (
            "'; DROP TABLE tasks; --",
            {"day": today, "count": "x"},
            {"day": today, "count": -5},
            {"day": today, "count": 10**12},
            [1, 2],
        ):
            self.book.set_setting(SUGGESTION_REROLL, stored)
            self.assertEqual(self.book.suggestions.today(), shown, stored)

    def test_doing_one_adds_it_off_the_dailies_and_logs_it(self) -> None:
        item = self.book.suggestions.today()[0]
        outcome = self.book.suggestions.do(item.title)
        self.assertEqual(outcome.xp, item.rarity.xp)
        state = next(s for s in self.book.tasks.states() if s.task.title == item.title)
        self.assertFalse(state.task.starred, "not pinned to the dailies")
        self.assertFalse(state.task.weekdays, "no schedule")
        self.assertTrue(state.done_today)
        self.assertNotIn(item, self.book.suggestions.today(), "it's yours now")
        with self.assertRaises(UserError):
            self.book.suggestions.do(item.title)
        with self.assertRaises(UserError):
            self.book.suggestions.do("Not a default task")

    def test_a_deleted_default_comes_back_with_its_history(self) -> None:
        item = self.book.suggestions.today()[0]
        task = self.book.routine.adopt(item.title)
        self.book.tasks.delete(task.id)
        self.book.suggestions.do(item.title)
        again = next(s for s in self.book.tasks.states() if s.task.title == item.title)
        self.assertEqual(again.task.id, task.id)

    def test_its_line_says_what_it_pays(self) -> None:
        item = next(i for i in CATALOGUE if i.rarity is Rarity.UNCOMMON)
        line = idea_line(item)
        self.assertTrue(line.startswith(f"Uncommon  ·  +{Rarity.UNCOMMON.xp} XP  ·  "))
        self.assertIn(coin_text(3), line)


class LateDutyTests(BookCase):
    def test_a_log_covers_its_day_or_one_missed_before_it(self) -> None:
        due = [MONDAY, FRIDAY]
        end = MONDAY + timedelta(days=7)
        self.assertEqual(covered(due, {MONDAY}, end), {MONDAY})
        self.assertEqual(covered(due, {WEDNESDAY}, end), {MONDAY}, "done late")
        self.assertEqual(covered(due, {FRIDAY}, end), {FRIDAY}, "one log, one day")
        self.assertEqual(covered(due, {MONDAY - timedelta(days=1)}, end), set(), "not early")
        self.assertEqual(covered(due, set(), end), set())

    def test_a_missed_duty_can_be_done_late_and_counts_for_its_day(self) -> None:
        task = self.book.tasks.add(
            "Bins out", Rarity.COMMON, (DEFAULT_SKILL,), weekdays=weekday_bit(MONDAY)
        )
        (duty,) = board_of(self.book).week
        self.assertEqual((duty.badge, duty.due, duty.late), ("MISSED MON", "", "was due Monday"))
        outcome = self.book.tasks.log(task.id)
        self.assertEqual(outcome.xp, Rarity.COMMON.xp, "full XP")
        (monday,) = self.book.tasks.weekly_duties()
        self.assertTrue(monday.done, "Monday shows done")
        self.assertEqual(board_of(self.book).week, [], "nothing left to do")

    def test_last_weeks_missed_duty_can_be_done_late_until_it_is_next_due(self) -> None:
        task = self.book.tasks.add(
            "Bins out", Rarity.COMMON, (DEFAULT_SKILL,), weekdays=weekday_bit(FRIDAY)
        )
        self.day = WEDNESDAY + timedelta(days=5)  # the Monday after
        (duty,) = board_of(self.book).week
        self.assertEqual((duty.badge, duty.late), ("MISSED FRI", "was due Friday"), "one card")
        self.book.tasks.log(task.id)
        self.assertEqual(
            [d.badge for d in board_of(self.book).week], ["FRI"], "done late; this Friday waits"
        )
        self.day = FRIDAY + timedelta(days=7)
        (duty,) = board_of(self.book).week
        self.assertEqual(duty.badge, "TODAY", "and due again on Friday")

    def test_last_weeks_missed_duty_goes_once_it_is_due_again(self) -> None:
        self.day = WEDNESDAY + timedelta(days=5)  # Monday
        self.book.tasks.add("Sweep", Rarity.COMMON, (DEFAULT_SKILL,), weekdays=weekday_bit(MONDAY))
        self.assertEqual([d.badge for d in board_of(self.book).week], ["TODAY"])

    def test_last_weeks_duty_done_on_time_is_not_carried(self) -> None:
        task = self.book.tasks.add(
            "Bins out", Rarity.COMMON, (DEFAULT_SKILL,), weekdays=weekday_bit(FRIDAY)
        )
        self.day = FRIDAY
        self.book.tasks.log(task.id)
        self.day = FRIDAY + timedelta(days=3)  # Monday
        self.assertEqual([d.badge for d in board_of(self.book).week], ["FRI"])
        self.assertEqual(
            [d.day for d in self.book.tasks.weekly_duties()], [FRIDAY + timedelta(days=7)]
        )

    def test_a_duty_made_this_week_was_not_missed_last_week(self) -> None:
        self.day = WEDNESDAY + timedelta(days=5)  # Monday
        self.book.tasks.add(
            "Bins out", Rarity.COMMON, (DEFAULT_SKILL,), weekdays=weekday_bit(FRIDAY)
        )
        self.assertEqual([d.badge for d in board_of(self.book).week], ["FRI"])

    def test_later_duties_still_wait(self) -> None:
        self.assertEqual(duty_marks(FRIDAY, WEDNESDAY), ("FRI", "is due Friday", ""))
        self.assertEqual(duty_marks(WEDNESDAY, WEDNESDAY), ("TODAY", "", ""))


if __name__ == "__main__":
    unittest.main()
