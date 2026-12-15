"""Tests for monthly and yearly tasks: their dates, lists, storage, sync and screens.

A monthly task is due on a day of the month and a yearly one on a date; a day a
month doesn't have falls on its last day. Each has its own list, shows in Duties
today on its day, and when missed stays until done late, as weekly duties do.
Also a profile from before them (schema 17), an older device's changes, and
hostile values in a merge.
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

from numbergoup.domain.dated import describe_dated, due_dates, fits, on_day, ordinal
from numbergoup.domain.errors import UserError
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.schedule import EVERY_DAY
from numbergoup.domain.skills import DEFAULT_SKILL
from numbergoup.pocket.board import MONTHLY, YEARLY, board_of, duty_marks
from numbergoup.pocket.today import today_of
from numbergoup.pocket.words import empty_list
from numbergoup.service.book import Book
from numbergoup.storage.database import Database
from numbergoup.storage.schema import SCHEMA_VERSION
from numbergoup.sync.changes import Change
from numbergoup.wording.item_cards import task_card

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "schema_v17.sql"
MID_DECEMBER = date(2026, 12, 15)


class DateRuleTests(unittest.TestCase):
    def test_a_day_the_month_lacks_falls_on_its_last(self) -> None:
        self.assertEqual(on_day(2027, 4, 31), date(2027, 4, 30))
        self.assertEqual(on_day(2027, 2, 29), date(2027, 2, 28))
        self.assertEqual(on_day(2028, 2, 29), date(2028, 2, 29), "a leap year has it")
        self.assertEqual(on_day(2027, 1, 31), date(2027, 1, 31))

    def test_due_dates_across_months_and_years(self) -> None:
        first, last = date(2026, 11, 1), date(2027, 3, 31)
        self.assertEqual(
            due_dates(31, 0, first, last),
            [date(2026, 11, 30), date(2026, 12, 31), date(2027, 1, 31), date(2027, 2, 28),
             date(2027, 3, 31)],
        )  # fmt: skip
        self.assertEqual(due_dates(3, 3, first, last), [date(2027, 3, 3)])
        self.assertEqual(due_dates(15, 0, date(2026, 12, 16), date(2026, 12, 31)), [])
        self.assertEqual(due_dates(0, 0, first, last), [], "not dated")
        self.assertEqual(due_dates(1, 0, last, first), [], "backwards")

    def test_which_schedules_fit_and_how_they_read(self) -> None:
        self.assertTrue(fits(31, 0))
        self.assertTrue(fits(29, 2), "29 February, in leap years")
        for bad in ((30, 2), (31, 4), (0, 0), (32, 0), (1, 13), (-1, 0), (1, -1)):
            self.assertFalse(fits(*bad), bad)
        self.assertEqual(describe_dated(15, 0), "Monthly on the 15th")
        self.assertEqual(describe_dated(3, 3), "Yearly on 3 Mar")
        self.assertEqual(describe_dated(0, 0), "Not scheduled")
        self.assertEqual([ordinal(n) for n in (1, 2, 3, 4, 11, 12, 13, 21, 22, 23, 31)],
                         ["1st", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st", "22nd",
                          "23rd", "31st"])  # fmt: skip

    def test_dated_badges_name_the_date(self) -> None:
        today = MID_DECEMBER
        self.assertEqual(duty_marks(today, today, dated=True), ("TODAY", "", ""))
        self.assertEqual(
            duty_marks(date(2026, 12, 20), today, dated=True),
            ("20 DEC", "is due 20 December", ""),
        )
        self.assertEqual(
            duty_marks(date(2026, 11, 20), today, dated=True),
            ("MISSED 20 NOV", "", "was due 20 November"),
        )


class BookCase(unittest.TestCase):
    """A fresh profile whose clock reads ``self.day`` (15 December 2026 to begin with)."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.day = MID_DECEMBER
        self.database = Database(Path(self._dir.name) / "book.db")
        self.addCleanup(self.database.close)
        self.book = Book(self.database, clock=lambda: self.day)

    def add(self, title: str, month_day: int, month: int = 0) -> int:
        task = self.book.tasks.add(title, Rarity.COMMON, (DEFAULT_SKILL,),
                                   dated=(month_day, month))  # fmt: skip
        return task.id

    def listed(self, *, yearly: bool = False) -> list[tuple[str, date, bool]]:
        tasks = self.book.tasks
        duties = tasks.yearly_tasks() if yearly else tasks.monthly_tasks()
        return [(d.task.title, d.day, d.done) for d in duties]


class MonthlyTests(BookCase):
    def test_one_made_after_its_day_has_missed_nothing(self) -> None:
        self.add("Pay the rent", 1)
        self.assertEqual(self.listed(), [], "this month's 1st came before it was set")
        self.day = date(2027, 1, 1)
        self.assertEqual(self.listed(), [("Pay the rent", date(2027, 1, 1), False)])

    def test_its_day_shows_ahead_and_today_it_is_due(self) -> None:
        rent = self.add("Pay the rent", 20)
        self.assertEqual(self.listed(), [("Pay the rent", date(2026, 12, 20), False)])
        board = board_of(self.book)
        self.assertEqual([(d.badge, d.due) for d in board.month],
                         [("20 DEC", "is due 20 December")])  # fmt: skip
        self.assertFalse(any(d.task.id == rent for d in self.book.tasks.due_today()))
        self.day = date(2026, 12, 20)
        self.assertEqual([d.task.id for d in self.book.tasks.due_today()], [rent])
        self.assertEqual([t.title for t in today_of(self.book).duties], ["Pay the rent"])
        self.book.tasks.log(rent)
        self.assertEqual(self.listed(), [("Pay the rent", date(2026, 12, 20), True)])
        self.assertEqual(board_of(self.book).month, [], "done: it leaves the list")
        self.assertTrue(board_of(self.book).any_monthly)
        self.assertEqual([t.title for t in today_of(self.book).done], ["Pay the rent"])

    def test_a_missed_one_stays_until_done_late(self) -> None:
        rent = self.add("Pay the rent", 20)
        self.day = date(2027, 1, 5)
        self.assertEqual(self.listed(), [("Pay the rent", date(2026, 12, 20), False)])
        (duty,) = board_of(self.book).month
        self.assertEqual((duty.badge, duty.late), ("MISSED 20 DEC", "was due 20 December"))
        self.book.tasks.log(rent)
        self.assertEqual(self.listed(), [("Pay the rent", date(2027, 1, 20), False)],
                         "done late: this month's shows again")  # fmt: skip

    def test_the_31st_is_a_short_months_last_day(self) -> None:
        self.add("Balance the books", 31)
        self.day = date(2027, 2, 1)
        self.book.tasks.log(self.book.tasks.monthly_tasks()[0].task.id)  # January's, late
        self.day = date(2027, 2, 28)
        self.assertEqual(self.listed(), [("Balance the books", date(2027, 2, 28), False)])

    def test_dated_tasks_stay_off_the_dailies_and_challenges(self) -> None:
        rent = self.add("Pay the rent", 15)
        self.assertNotIn(rent, [s.task.id for s in self.book.tasks.daily()])
        for _ in range(5):
            self.assertNotIn(rent, [s.task.id for s in self.book.challenges.today()])
            self.book.challenges.reroll()

    def test_the_calendar_shows_it_on_its_days(self) -> None:
        rent = self.add("Pay the rent", 31)
        self.add("Birthday card for Sam", 2, 1)
        days = self.book.calendar.days(MID_DECEMBER, date(2027, 2, 28))
        due = {d.day: d.due for d in days if d.due}
        self.assertEqual(due, {date(2026, 12, 31): ("Pay the rent",),
                               date(2027, 1, 2): ("Birthday card for Sam",),
                               date(2027, 1, 31): ("Pay the rent",),
                               date(2027, 2, 28): ("Pay the rent",)})  # fmt: skip
        self.day = date(2026, 12, 31)
        self.book.tasks.log(rent)
        self.assertEqual(self.book.calendar.on(self.day).due, (), "done")

    def test_schedules_replace_each_other(self) -> None:
        rent = self.add("Pay the rent", 15)
        self.book.tasks.set_schedule(rent, EVERY_DAY)
        task = self.book.tasks.states()[0].task
        self.assertEqual((task.is_dated, task.is_every_day), (False, True))
        self.book.tasks.set_dated(rent, 3, 3)
        task = self.book.tasks.states()[0].task
        self.assertEqual((task.weekdays, task.is_yearly, task.due_from), (0, True, self.day))
        self.assertEqual(task.schedule, "Yearly on 3 Mar")
        self.assertIn("yearly task", task_card(self.book.tasks.states()[0]).kind)
        self.book.tasks.set_schedule(rent, 0)
        task = self.book.tasks.states()[0].task
        self.assertFalse(task.is_scheduled)
        self.assertIsNone(task.due_from)

    def test_days_a_month_cant_have_are_refused(self) -> None:
        rent = self.add("Pay the rent", 15)
        for bad in ((31, 4), (30, 2), (0, 0), (32, 0), (1, 13)):
            with self.assertRaises(UserError):
                self.book.tasks.set_dated(rent, *bad)
            if bad != (0, 0):  # adding with (0, 0) is adding with no dates
                with self.assertRaises(UserError):
                    self.add(f"Bad {bad}", *bad)
        self.assertEqual(self.book.tasks.states()[0].task.month_day, 15)


class YearlyTests(BookCase):
    def test_a_yearly_task_waits_for_its_date_and_can_be_done_late(self) -> None:
        card = self.add("Birthday card for Sam", 2, 1)
        self.assertEqual(self.listed(yearly=True), [], "January is next year")
        self.day = date(2027, 1, 1)
        self.assertEqual(self.listed(yearly=True),
                         [("Birthday card for Sam", date(2027, 1, 2), False)])  # fmt: skip
        self.day = date(2027, 3, 1)
        (duty,) = board_of(self.book).year
        self.assertEqual(duty.badge, "MISSED 2 JAN")
        self.book.tasks.log(card)
        self.assertEqual(board_of(self.book).year, [])
        self.assertEqual(self.listed(), [], "not on the Monthlies")

    def test_a_leap_day_falls_on_28_february_in_other_years(self) -> None:
        party = self.add("Leap day party", 29, 2)
        self.day = date(2027, 2, 28)
        self.assertEqual(self.listed(yearly=True),
                         [("Leap day party", date(2027, 2, 28), False)])  # fmt: skip
        self.book.tasks.log(party)
        self.day = date(2028, 2, 1)
        self.assertEqual(self.listed(yearly=True)[-1][1], date(2028, 2, 29))

    def test_empty_lists_say_how_to_add_one(self) -> None:
        self.assertIn("No monthly", empty_list(MONTHLY, False))
        self.assertIn("caught up", empty_list(MONTHLY, True))
        self.assertIn("No yearly", empty_list(YEARLY, False))


class SyncTests(BookCase):
    def uid(self, task_id: int) -> str:
        row = self.database.connection.execute("SELECT uid FROM tasks WHERE id = ?", (task_id,))
        return str(row.fetchone()[0])

    def change(self, task_id: int) -> Change:
        uid = self.uid(task_id)
        (found,) = [c for c in self.book.changes_since() if c.uid == uid]
        return found

    def test_changes_carry_the_dates(self) -> None:
        rent = self.add("Pay the rent", 20)
        data = self.change(rent).data
        self.assertEqual((data["month_day"], data["month"], data["due_from"]),
                         (20, 0, MID_DECEMBER.isoformat()))  # fmt: skip

    def test_an_older_devices_change_keeps_the_dates(self) -> None:
        rent = self.add("Pay the rent", 20)
        older = dict(self.change(rent).data, title="Pay the rent (all of it)")
        for name in ("month_day", "month", "due_from"):
            del older[name]
        result = self.book.merge([Change("task", self.uid(rent), self.database.clock.next(),
                                         older)])  # fmt: skip
        self.assertEqual((result.applied, result.rejected), (1, 0))
        task = self.book.tasks.states()[0].task
        self.assertEqual((task.title, task.month_day, task.due_from),
                         ("Pay the rent (all of it)", 20, MID_DECEMBER))  # fmt: skip

    def test_hostile_dates_are_refused_or_harmless(self) -> None:
        rent = self.add("Pay the rent", 20)
        data = self.change(rent).data
        hostile: list[dict[str, object]] = [
            {"month_day": 32}, {"month_day": -1}, {"month_day": "20; DROP TABLE tasks"},
            {"month": 13}, {"month": [1]}, {"month_day": None}, {"due_from": "x" * 500},
        ]  # fmt: skip
        changes = [
            Change("task", self.uid(rent), self.database.clock.next(), dict(data, **values))
            for values in hostile
        ]
        result = self.book.merge(changes)
        self.assertEqual((result.applied, result.rejected), (0, len(hostile)))
        task = self.book.tasks.states()[0].task
        self.assertEqual((task.month_day, task.month), (20, 0))
        # A date that fits the columns but no month (31 February) is read as unscheduled,
        # and a damaged due_from as none.
        odd = dict(data, month_day=31, month=2, due_from="not a day")
        self.book.merge([Change("task", self.uid(rent), self.database.clock.next(), odd)])
        task = self.book.tasks.states()[0].task
        self.assertEqual((task.is_yearly, task.due_from), (True, None))
        # With no due_from, this year's 28 February counts: missed, to be done late.
        self.assertEqual(self.listed(yearly=True), [("Pay the rent", date(2026, 2, 28), False)])


class SchemaSeventeenTests(unittest.TestCase):
    """A profile saved before monthly and yearly tasks (schema 17) opens and keeps them."""

    def test_it_opens_with_its_duties_and_logs(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "book.db"
            connection = sqlite3.connect(path)
            connection.executescript(FIXTURE.read_text(encoding="utf-8"))
            connection.commit()
            connection.close()
            database = Database(path)
            try:
                book = Book(database, clock=lambda: date(2026, 12, 14))
                states = {s.task.title: s for s in book.tasks.states()}
                bins, rent = states["Bins out"], states["Pay the rent"]
                self.assertEqual((bins.task.weekdays, bins.done_today), (1, True))
                self.assertFalse(rent.task.is_dated)
                book.tasks.set_dated(rent.task.id, 14)
                self.assertEqual([d.task.title for d in book.tasks.monthly_tasks()],
                                 ["Pay the rent"])  # fmt: skip
                version = database.connection.execute("PRAGMA user_version").fetchone()[0]
                self.assertEqual(version, SCHEMA_VERSION)
            finally:
                database.close()


if __name__ == "__main__":
    unittest.main()
