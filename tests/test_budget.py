"""Tests for the budget: amounts, the month against the plan, the service, and syncing.

Also that a profile from before the budget (schema 10) still opens.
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

from numbergoup.domain.budget import (
    MAX_NOTE_LENGTH,
    BudgetLine,
    Category,
    Entry,
    Flow,
    build_month,
    clean_name,
    clean_note,
)
from numbergoup.domain.errors import UserError
from numbergoup.domain.money import MAX_AMOUNT, format_amount, parse_amount
from numbergoup.service.book import Book
from numbergoup.service.hub import TOPIC_BUDGET
from numbergoup.storage.database import Database
from numbergoup.storage.schema import SCHEMA_VERSION
from numbergoup.sync.changes import Change
from numbergoup.sync.handshake import PROTOCOL_VERSION

MONDAY = date(2026, 12, 7)
DECEMBER = date(2026, 12, 1)
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "schema_v10.sql"


class MoneyTests(unittest.TestCase):
    def test_amounts_as_people_type_them(self) -> None:
        for typed, cents in (
            ("12", 1200), ("12.5", 1250), ("12.50", 1250), (" 0.07 ", 7), ("1,200", 120000),
            ("$1,234.56", 123456), ("€ 3", 300), ("1000000000", MAX_AMOUNT),
        ):  # fmt: skip
            self.assertEqual(parse_amount(typed), cents, typed)

    def test_what_isnt_an_amount_is_refused(self) -> None:
        for typed in (
            "", "abc", "-5", "1.234", "12,34", "1,2345", "1e3", "0", "0.00", "1000000000.01",
            "12.5.0", "NaN", "∞", "١٢",
        ):  # fmt: skip
            with self.assertRaises(UserError, msg=typed):
                parse_amount(typed)

    def test_nothing_can_be_allowed_as_zero(self) -> None:
        self.assertEqual(parse_amount("", zero=True), 0)
        self.assertEqual(parse_amount("0", zero=True), 0)

    def test_amounts_written_back(self) -> None:
        self.assertEqual(format_amount(0), "0.00")
        self.assertEqual(format_amount(7), "0.07")
        self.assertEqual(format_amount(123456), "1,234.56")
        self.assertEqual(format_amount(-1250), "−12.50")
        for cents in (1, 99, 100, 123456789):
            self.assertEqual(parse_amount(format_amount(cents)), cents, "they read back")


class MonthTests(unittest.TestCase):
    def test_entries_go_against_the_plan_and_the_unplanned_get_lines_of_their_own(self) -> None:
        categories = [
            Category(1, "Groceries", Flow.SPENDING, 40000),
            Category(2, "Wages", Flow.INCOME, 300000),
            Category(3, "Rent", Flow.SPENDING, 150000),
        ]
        entries = [
            Entry(1, date(2026, 12, 1), "Wages", Flow.INCOME, 320000),
            Entry(2, date(2026, 12, 5), "groceries", Flow.SPENDING, 12050, "market"),
            Entry(3, date(2026, 12, 6), "Groceries", Flow.SPENDING, 30000),
            Entry(4, date(2026, 12, 3), "Gifts", Flow.SPENDING, 2500),
        ]
        month = build_month(DECEMBER, categories, entries)
        self.assertEqual(
            [(line.name, line.planned, line.actual, line.in_plan) for line in month.lines],
            [
                ("Wages", 300000, 320000, True),
                ("Groceries", 40000, 42050, True),
                ("Rent", 150000, 0, True),
                ("Gifts", 0, 2500, False),
            ],
        )
        self.assertEqual([entry.id for entry in month.entries], [3, 2, 4, 1], "newest first")
        self.assertEqual(month.actual(Flow.SPENDING), 44550)
        self.assertEqual(month.left, 320000 - 44550)
        self.assertEqual(month.planned_left, 300000 - 190000)
        groceries = month.lines[1]
        self.assertEqual(groceries.left, -2050, "over")
        self.assertGreater(groceries.share, 1)

    def test_a_name_planned_twice_adds_up(self) -> None:
        twice = [Category(1, "Food", Flow.SPENDING, 100), Category(2, "food", Flow.SPENDING, 50)]
        (line,) = build_month(DECEMBER, twice, []).lines
        self.assertEqual(line.planned, 150)

    def test_shares(self) -> None:
        self.assertEqual(BudgetLine("A", Flow.SPENDING, 0, 0).share, 0)
        self.assertEqual(BudgetLine("A", Flow.SPENDING, 0, 5).share, 1)
        self.assertEqual(BudgetLine("A", Flow.SPENDING, 200, 50).share, 0.25)

    def test_names_and_notes_are_tidied(self) -> None:
        self.assertEqual(clean_name("  Eating   out "), "Eating out")
        self.assertEqual(clean_note("  "), "")
        for bad in ("", "   ", "x" * 41):
            with self.assertRaises(UserError):
                clean_name(bad)
        with self.assertRaises(UserError):
            clean_note("x" * (MAX_NOTE_LENGTH + 1))


class BudgetServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        database = Database(Path(self._dir.name) / "book.db")
        self.addCleanup(database.close)
        self.book = Book(database, clock=lambda: MONDAY)
        self.heard: list[str] = []
        self.book.subscribe(self.heard.append)
        self.budget = self.book.budget
        self.wages = self.budget.add_category("Wages", Flow.INCOME, "3,000")
        self.food = self.budget.add_category("Groceries", Flow.SPENDING, "400")

    def test_planning_and_spending(self) -> None:
        self.assertIn(TOPIC_BUDGET, self.heard)
        self.assertEqual([c.name for c in self.budget.categories()], ["Wages", "Groceries"])
        self.budget.add_entry(MONDAY, "groceries", "120.50", "  market ")
        entry = self.budget.month(MONDAY).entries[0]
        self.assertEqual(entry.category, "Groceries", "named as planned")
        self.assertEqual((entry.flow, entry.amount), (Flow.SPENDING, 12050))
        self.assertEqual(entry.note, "market")
        self.assertEqual(self.budget.month(date(2027, 1, 15)).entries, (), "January is empty")

    def test_a_name_is_used_once_whatever_its_case(self) -> None:
        with self.assertRaisesRegex(UserError, "already a category called “Groceries”"):
            self.budget.add_category("GROCERIES", Flow.SPENDING, "10")
        with self.assertRaises(UserError):
            self.budget.change_category(self.wages.id, "groceries", Flow.INCOME, "1")
        self.budget.change_category(self.food.id, "GROCERIES", Flow.SPENDING, "400")

    def test_money_needs_a_planned_category_and_a_real_amount(self) -> None:
        with self.assertRaisesRegex(UserError, "Plan a category first"):
            self.budget.add_entry(MONDAY, "Gifts", "10")
        for amount in ("0", "-3", "lots"):
            with self.assertRaises(UserError):
                self.budget.add_entry(MONDAY, "Groceries", amount)
        self.assertEqual(self.budget.month(MONDAY).entries, ())

    def test_renaming_a_category_takes_its_entries_along_in_every_month(self) -> None:
        self.budget.add_entry(date(2026, 11, 20), "Groceries", "50")
        self.budget.add_entry(MONDAY, "Groceries", "70")
        self.budget.change_category(self.food.id, "Food", Flow.SPENDING, "450")
        for day in (date(2026, 11, 1), MONDAY):
            names = {entry.category for entry in self.budget.month(day).entries}
            self.assertEqual(names, {"Food"}, day)
        (line,) = [line for line in self.budget.month(MONDAY).lines if line.name == "Food"]
        self.assertEqual((line.planned, line.actual), (45000, 7000))

    def test_deleting_a_category_keeps_its_entries_unplanned(self) -> None:
        self.budget.add_entry(MONDAY, "Groceries", "70")
        gone = self.budget.delete_category(self.food.id)
        self.assertEqual(gone.name, "Groceries")
        line = self.budget.month(MONDAY).lines[-1]
        self.assertEqual((line.name, line.in_plan, line.actual), ("Groceries", False, 7000))
        with self.assertRaisesRegex(UserError, "no longer exists"):
            self.budget.delete_category(self.food.id)

    def test_changing_and_deleting_an_entry(self) -> None:
        entry = self.budget.add_entry(MONDAY, "Groceries", "70")
        changed = self.budget.change_entry(
            entry.id, day=date(2026, 12, 2), category="Wages", amount="80", note="refund"
        )
        self.assertEqual(changed.flow, Flow.INCOME, "under Wages now")
        self.assertEqual((changed.amount, changed.note), (8000, "refund"))
        self.assertEqual(self.budget.month(MONDAY).entries, (changed,))
        self.assertEqual(self.budget.delete_entry(entry.id), changed)
        self.assertEqual(self.budget.month(MONDAY).entries, ())
        with self.assertRaisesRegex(UserError, "no longer exists"):
            self.budget.delete_entry(entry.id)

    def test_an_unplanned_entry_can_stay_unplanned_when_changed(self) -> None:
        entry = self.budget.add_entry(MONDAY, "Groceries", "70")
        self.budget.delete_category(self.food.id)
        changed = self.budget.change_entry(
            entry.id, day=MONDAY, category="Groceries", amount="75", note=""
        )
        self.assertEqual((changed.category, changed.amount), ("Groceries", 7500))


class BudgetSyncTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        folder = Path(self._dir.name)
        self.books = []
        for name in ("computer", "phone"):
            database = Database(folder / f"{name}.db")
            self.addCleanup(database.close)
            self.books.append(Book(database, clock=lambda: MONDAY))
        self.computer, self.phone = self.books

    def sync(self) -> None:
        self.phone.merge(self.computer.changes_since())
        self.computer.merge(self.phone.changes_since())

    def test_the_plan_and_entries_travel_both_ways_with_changes_and_deletes(self) -> None:
        self.assertGreaterEqual(PROTOCOL_VERSION, 4, "the budget needs the newer protocol")
        food = self.computer.budget.add_category("Groceries", Flow.SPENDING, "400")
        self.computer.budget.add_entry(MONDAY, "Groceries", "70")
        self.sync()
        (entry,) = self.phone.budget.month(MONDAY).entries
        self.assertEqual((entry.category, entry.amount), ("Groceries", 7000))
        self.phone.budget.change_entry(
            entry.id, day=MONDAY, category="Groceries", amount="75", note="market"
        )
        self.sync()
        self.assertEqual(self.computer.budget.month(MONDAY).entries[0].note, "market")
        self.computer.budget.change_category(food.id, "Food", Flow.SPENDING, "500")
        self.sync()
        line = self.phone.budget.month(MONDAY).lines[0]
        self.assertEqual((line.name, line.planned, line.actual), ("Food", 50000, 7500))
        self.phone.budget.delete_entry(self.phone.budget.month(MONDAY).entries[0].id)
        self.sync()
        self.assertEqual(self.computer.budget.month(MONDAY).entries, ())

    def category(self, **data: object) -> Change:
        good: dict[str, object] = {
            "name": "Groceries", "flow": "spending", "amount": 40000,
            "created_at": "2026-12-07T08:00:00", "updated_at": "2026-12-07T08:00:00",
        }  # fmt: skip
        good.update(data)
        return Change("budget_category", "c" * 32, "1800000000000-0000-00000000000000ff", good)

    def entry(self, **data: object) -> Change:
        good: dict[str, object] = {
            "day": "2026-12-07", "category": "Groceries", "flow": "spending", "amount": 7000,
            "note": "", "created_at": "2026-12-07T08:00:00", "updated_at": "2026-12-07T08:00:00",
        }  # fmt: skip
        good.update(data)
        return Change("budget_entry", "e" * 32, "1800000000000-0000-00000000000000ff", good)

    def test_hostile_categories_and_entries_are_refused_and_the_rest_merge(self) -> None:
        hostile = [
            self.category(name=""), self.category(name="   "), self.category(name="x" * 41),
            self.category(flow="borrowing"), self.category(flow=None), self.category(amount=-1),
            self.category(amount=12.5), self.category(amount=MAX_AMOUNT + 1),
            self.category(amount="lots"), self.category(amount=[1]), self.category(name={"a": 1}),
            self.entry(day="2026-02-30"), self.entry(day="'; DROP TABLE budget_entries; --"),
            self.entry(amount=0), self.entry(amount=-500), self.entry(amount=1e20),
            self.entry(amount=70.5), self.entry(category=""), self.entry(flow="sideways"),
            self.entry(note="x" * 201), self.entry(note=None), self.entry(created_at=None),
        ]  # fmt: skip
        for change in hostile:
            result = self.phone.merge([change])
            self.assertEqual((result.applied, result.rejected), (0, 1), change.data)
        self.assertEqual(self.phone.budget.categories(), [])
        sql = "Robert'); DROP TABLE budget_entries; --"
        result = self.phone.merge([self.category(name="Food"), self.entry(note=sql)])
        self.assertEqual(result.applied, 2)
        (entry,) = self.phone.budget.month(MONDAY).entries
        self.assertEqual((entry.note, entry.category), (sql, "Groceries"), "kept as text")
        self.assertFalse(self.phone.budget.month(MONDAY).lines[-1].in_plan, "Groceries isn't")

    def test_the_same_name_planned_on_both_devices_still_adds_up(self) -> None:
        self.computer.budget.add_category("Food", Flow.SPENDING, "100")
        self.phone.budget.add_category("food", Flow.SPENDING, "50")
        self.sync()
        (line,) = self.computer.budget.month(MONDAY).lines
        self.assertEqual(line.planned, 15000)


class SchemaTenTests(unittest.TestCase):
    """A profile saved before the budget (schema 10) opens, keeps everything, and gains it."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.path = Path(self._dir.name) / "book.db"
        connection = sqlite3.connect(self.path)
        connection.executescript(FIXTURE.read_text(encoding="utf-8"))
        connection.execute("PRAGMA user_version = 10")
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
        self.assertEqual(book.budget.categories(), [])
        day = book.calendar.on(date(2026, 12, 3))
        self.assertEqual([event.title for event in day.events], ["Market day"])
        self.assertEqual(day.done, ("Water the ferns",))
        self.assertEqual(day.bullets, 1)
        guild = book.calendar.on(date(2026, 12, 4)).events
        self.assertEqual([(e.time, e.title) for e in guild], [("19:00", "Guild meeting")])

    def test_it_gains_a_budget_that_syncs(self) -> None:
        book = self.open()
        before = {change.uid for change in book.changes_since()}
        book.budget.add_category("Groceries", Flow.SPENDING, "400")
        book.budget.add_entry(date(2026, 12, 3), "Groceries", "12")
        new = [change for change in book.changes_since() if change.uid not in before]
        self.assertEqual([change.kind for change in new], ["budget_category", "budget_entry"])


if __name__ == "__main__":
    unittest.main()
