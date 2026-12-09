"""Tests for savings goals: progress, pace, a month's growth, quick money, and syncing.

Also that a profile from before goals (schema 12) still opens.
"""

from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.domain.budget import Flow
from numbergoup.domain.errors import UserError
from numbergoup.domain.goals import (
    Contribution,
    Goal,
    GoalProgress,
    Growth,
    build_progress,
    clean_goal_name,
    months_left,
)
from numbergoup.service.book import Book
from numbergoup.service.hub import TOPIC_BUDGET
from numbergoup.storage.database import Database
from numbergoup.storage.schema import SCHEMA_VERSION
from numbergoup.sync.changes import Change
from numbergoup.sync.handshake import PROTOCOL_VERSION

THURSDAY = date(2026, 12, 10)
DECEMBER = date(2026, 12, 1)
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "schema_v12.sql"


class GoalRuleTests(unittest.TestCase):
    def test_months_left_count_this_one(self) -> None:
        self.assertEqual(months_left(THURSDAY, date(2027, 6, 30)), 7)
        self.assertEqual(months_left(THURSDAY, date(2026, 12, 31)), 1)
        self.assertEqual(months_left(THURSDAY, date(2026, 1, 1)), 1, "passed: at least one")

    def test_progress_share_and_reaching_it(self) -> None:
        goal = Goal(1, "Holiday", 300000, date(2027, 6, 30))
        half = GoalProgress(goal, 150000)
        self.assertEqual((half.left, half.share, half.reached), (150000, 0.5, False))
        over = GoalProgress(goal, 310000)
        self.assertEqual((over.left, over.share, over.reached), (0, 1.0, True))

    def test_a_month_s_pace_rounds_up_so_its_reached_in_time(self) -> None:
        goal = Goal(1, "Holiday", 300000, date(2027, 6, 30))
        self.assertEqual(GoalProgress(goal, 124000).monthly(THURSDAY), 25143)  # 176,000 / 7
        self.assertIsNone(GoalProgress(goal, 300000).monthly(THURSDAY), "reached")
        self.assertIsNone(GoalProgress(Goal(2, "Laptop", 150000), 0).monthly(THURSDAY), "no day")

    def test_contributions_find_their_goal_and_month(self) -> None:
        goals = [Goal(1, "Holiday", 300000), Goal(2, "Fund", 50000)]
        given = [
            Contribution(1, date(2026, 11, 5), "Holiday", 94000),
            Contribution(2, THURSDAY, "HOLIDAY", 30000),
            Contribution(3, date(2026, 10, 1), "Fund", 50000),
            Contribution(4, THURSDAY, "Gone", 1000),
        ]
        found = build_progress(goals, given, DECEMBER)
        self.assertEqual([(p.goal.name, p.saved, p.this_month) for p in found],
                         [("Holiday", 124000, 30000), ("Fund", 50000, 0)])  # fmt: skip

    def test_free_to_grow(self) -> None:
        self.assertEqual(Growth(DECEMBER, 320000, 158240, 71000).free, 90760)
        self.assertEqual(Growth(DECEMBER, 0, 4000, 0).free, -4000)

    def test_names_are_tidied_and_checked(self) -> None:
        self.assertEqual(clean_goal_name("  Holiday   in Japan "), "Holiday in Japan")
        for bad in ("", "   ", "x" * 41):
            with self.assertRaises(UserError, msg=bad):
                clean_goal_name(bad)


class GoalServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.today = THURSDAY
        self.database = Database(Path(self._dir.name) / "book.db")
        self.addCleanup(self.database.close)
        self.book = Book(self.database, clock=lambda: self.today)
        self.heard: list[str] = []
        self.book.subscribe(self.heard.append)
        self.goals = self.book.goals

    def test_setting_goals_and_putting_money_towards_them(self) -> None:
        holiday = self.goals.add_goal(" Holiday ", "$3,000", date(2027, 6, 30))
        self.assertEqual((holiday.name, holiday.target, holiday.due),
                         ("Holiday", 300000, date(2027, 6, 30)))  # fmt: skip
        self.assertIn(TOPIC_BUDGET, self.heard)
        put = self.goals.put_towards(holiday.id, "1,240")
        self.assertEqual((put.day, put.goal, put.amount), (THURSDAY, "Holiday", 124000))
        (progress,) = self.goals.progress()
        self.assertEqual((progress.saved, progress.this_month), (124000, 124000))

    def test_reached_goals_go_last(self) -> None:
        fund = self.goals.add_goal("Fund", "500")
        self.goals.add_goal("Laptop", "1500")
        self.goals.put_towards(fund.id, "500")
        self.assertEqual([p.goal.name for p in self.goals.progress()], ["Laptop", "Fund"])

    def test_a_name_is_used_once_and_bad_values_are_refused(self) -> None:
        holiday = self.goals.add_goal("Holiday", "3000")
        for bad in (lambda: self.goals.add_goal("HOLIDAY", "10"),
                    lambda: self.goals.add_goal("Laptop", "0"),
                    lambda: self.goals.add_goal("Laptop", "lots"),
                    lambda: self.goals.put_towards(holiday.id, "-5"),
                    lambda: self.goals.put_towards(holiday.id + 99, "5")):  # fmt: skip
            with self.assertRaises(UserError):
                bad()
        self.assertEqual([p.saved for p in self.goals.progress()], [0])

    def test_renaming_a_goal_takes_its_money_along(self) -> None:
        holiday = self.goals.add_goal("Holiday", "3000")
        self.goals.put_towards(holiday.id, "100")
        self.goals.change_goal(holiday.id, "Japan", "4000", date(2027, 3, 1))
        (progress,) = self.goals.progress()
        self.assertEqual((progress.goal.name, progress.goal.target, progress.saved),
                         ("Japan", 400000, 10000))  # fmt: skip
        self.goals.change_goal(holiday.id, "Japan", "4000", None)
        self.assertIsNone(self.goals.progress()[0].goal.due, "the day can be taken away")

    def test_deleting_a_goal_frees_its_money(self) -> None:
        self.book.budget.record(THURSDAY, Flow.INCOME, "Wages", "1000")
        holiday = self.goals.add_goal("Holiday", "3000")
        self.goals.put_towards(holiday.id, "400")
        self.assertEqual(self.goals.growth().free, 60000)
        self.assertEqual(self.goals.delete_goal(holiday.id).name, "Holiday")
        self.assertEqual((self.goals.progress(), self.goals.growth().free), ([], 100000))
        with self.assertRaises(UserError):
            self.goals.delete_goal(holiday.id)

    def test_a_month_s_growth_counts_only_its_own_money(self) -> None:
        budget = self.book.budget
        budget.record(THURSDAY, Flow.INCOME, "Wages", "3200")
        budget.record(THURSDAY, Flow.SPENDING, "Food", "182.40")
        budget.record(date(2026, 11, 30), Flow.SPENDING, "Food", "999")
        holiday = self.goals.add_goal("Holiday", "3000")
        self.goals.put_towards(holiday.id, "300")
        self.goals.put_towards(holiday.id, "940", date(2026, 11, 5))
        growth = self.goals.growth()
        self.assertEqual((growth.first, growth.income, growth.spending, growth.set_aside),
                         (DECEMBER, 320000, 18240, 30000))  # fmt: skip
        self.assertEqual(growth.free, 271760)
        self.assertEqual(self.goals.growth(date(2026, 11, 2)).set_aside, 94000)

    def test_quick_money_plans_a_new_category_at_nothing(self) -> None:
        budget = self.book.budget
        budget.add_category("Wages", Flow.INCOME, "3000")
        entry = budget.record(THURSDAY, Flow.SPENDING, " groceries ", "45", "market")
        self.assertEqual(
            (entry.category, entry.flow, entry.amount), ("groceries", Flow.SPENDING, 4500)
        )
        planned = {c.name: (c.flow, c.amount) for c in budget.categories()}
        self.assertEqual(planned["groceries"], (Flow.SPENDING, 0))
        budget.record(THURSDAY, Flow.SPENDING, "Groceries", "5")  # the same, whatever its case
        self.assertEqual(len(budget.categories()), 2)

    def test_quick_money_refuses_the_wrong_way_or_a_bad_amount_and_plans_nothing(self) -> None:
        budget = self.book.budget
        budget.add_category("Wages", Flow.INCOME, "3000")
        with self.assertRaisesRegex(UserError, "planned as income"):
            budget.record(THURSDAY, Flow.SPENDING, "wages", "10")
        with self.assertRaises(UserError):
            budget.record(THURSDAY, Flow.SPENDING, "Rent", "lots")
        self.assertEqual([c.name for c in budget.categories()], ["Wages"])

    def test_sql_in_a_goal_s_name_is_only_text(self) -> None:
        name = "x'); DROP TABLE budget_goals; --"
        self.goals.put_towards(self.goals.add_goal(name, "10").id, "1")
        self.assertEqual([(p.goal.name, p.saved) for p in self.goals.progress()], [(name, 100)])


class GoalSyncTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        folder = Path(self._dir.name)
        books = []
        for name in ("computer", "phone"):
            database = Database(folder / f"{name}.db")
            self.addCleanup(database.close)
            books.append(Book(database, clock=lambda: THURSDAY))
        self.computer, self.phone = books

    def sync(self) -> None:
        self.phone.merge(self.computer.changes_since())
        self.computer.merge(self.phone.changes_since())

    def test_goals_and_their_money_travel_both_ways(self) -> None:
        self.assertGreaterEqual(PROTOCOL_VERSION, 6, "goals need the newer protocol")
        holiday = self.computer.goals.add_goal("Holiday", "3000", date(2027, 6, 30))
        self.computer.goals.put_towards(holiday.id, "100")
        self.sync()
        (copy,) = self.phone.goals.progress()
        self.assertEqual((copy.goal.name, copy.goal.due, copy.saved),
                         ("Holiday", date(2027, 6, 30), 10000))  # fmt: skip
        self.phone.goals.put_towards(copy.goal.id, "50")
        self.sync()
        self.assertEqual(self.computer.goals.progress()[0].saved, 15000)
        self.computer.goals.delete_goal(holiday.id)
        self.sync()
        self.assertEqual(self.phone.goals.progress(), [])
        self.assertEqual(self.phone.goals.growth().set_aside, 0, "its money went too")

    def goal(self, **data: object) -> Change:
        good: dict[str, object] = {
            "name": "Holiday", "target": 300000, "due": "2027-06-30",
            "created_at": "2026-12-10T08:00:00", "updated_at": "2026-12-10T08:00:00",
        }  # fmt: skip
        good.update(data)
        return Change("budget_goal", "g" * 32, "1800000000000-0000-00000000000000ff", good)

    def contribution(self, **data: object) -> Change:
        good: dict[str, object] = {
            "day": "2026-12-10", "goal": "Holiday", "amount": 10000,
            "created_at": "2026-12-10T08:00:00", "updated_at": "2026-12-10T08:00:00",
        }  # fmt: skip
        good.update(data)
        return Change("budget_contribution", "c" * 32, "1800000000000-0000-00000000000000ff", good)

    def test_hostile_goals_and_money_are_refused_and_the_rest_merge(self) -> None:
        hostile = [
            self.goal(name=""), self.goal(name="x" * 41), self.goal(name=["Holiday"]),
            self.goal(target=0), self.goal(target=-5), self.goal(target=1.5),
            self.goal(target=10**12), self.goal(due="2027-13-01"),
            self.goal(due="'; DROP TABLE budget_goals; --"), self.goal(due=None),
            self.contribution(day="someday"), self.contribution(goal=""),
            self.contribution(amount=0), self.contribution(amount=-100),
            self.contribution(amount=0.5), self.contribution(amount={"cents": 1}),
        ]  # fmt: skip
        for change in hostile:
            result = self.phone.merge([change])
            self.assertEqual((result.applied, result.rejected), (0, 1), change.data)
        self.assertEqual(self.phone.merge([self.goal(due=""), self.contribution()]).applied, 2)
        (progress,) = self.phone.goals.progress()
        self.assertEqual((progress.goal.due, progress.saved), (None, 10000))


class SchemaTwelveTests(unittest.TestCase):
    """A profile saved before goals (schema 12) opens, keeps everything, and gains them."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.path = Path(self._dir.name) / "book.db"
        connection = sqlite3.connect(self.path)
        connection.executescript(FIXTURE.read_text(encoding="utf-8"))
        connection.execute("PRAGMA user_version = 12")
        connection.commit()
        connection.close()

    def open(self) -> Book:
        database = Database(self.path)
        self.addCleanup(database.close)
        return Book(database, clock=lambda: date(2026, 12, 3))

    def test_it_opens_with_everything_kept(self) -> None:
        book = self.open()
        connection = sqlite3.connect(self.path)
        self.addCleanup(connection.close)
        self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], SCHEMA_VERSION)
        day = book.calendar.on(date(2026, 12, 3))
        self.assertEqual([event.title for event in day.events], ["Market day"])
        self.assertEqual([note.text for note in day.notes], ["Bring the forms"])
        self.assertEqual(book.goals.growth().income, 160000)
        self.assertEqual(book.goals.progress(), [])

    def test_it_gains_goals_that_sync(self) -> None:
        book = self.open()
        before = {change.uid for change in book.changes_since()}
        goal = book.goals.add_goal("Holiday", "3000")
        book.goals.put_towards(goal.id, "100")
        new = [change for change in book.changes_since() if change.uid not in before]
        self.assertEqual([c.kind for c in new], ["budget_goal", "budget_contribution"])


if __name__ == "__main__":
    unittest.main()
