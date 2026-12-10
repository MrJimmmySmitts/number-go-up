"""Tests for the Coffers panel in the Town Square (Qt), run offscreen."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from checks import present, unlock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QInputDialog, QLabel
    from qt_fakes import choosing, qt_app

    from numbergoup.ui_qt.budget import entries as entries_module
    from numbergoup.ui_qt.budget import plan as plan_module
    from numbergoup.ui_qt.budget.panel import BudgetPanel
    from numbergoup.ui_qt.budget.rows import LineRow
    from numbergoup.ui_qt.widgets.date_picker import DatePicker
    from numbergoup.wording.budget import NO_ENTRIES, NO_PLAN
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from sealbox.keys import ScryptCost

from numbergoup.domain.budget import Flow
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book

CHEAP = ScryptCost(n=2**10)
MONDAY = date(2026, 12, 7)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class BudgetPanelTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def setUp(self) -> None:
        from numbergoup.ui_qt.app import MainWindow

        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        store = ProfileStore(Path(self._dir.name), cost=CHEAP)
        database, _ = store.create("Jim", "correct horse")
        self.book = Book(database, clock=lambda: MONDAY)
        self.addCleanup(unlock(self.book))
        self.book.budget.add_category("Wages", Flow.INCOME, "3,000")
        self.book.budget.add_category("Groceries", Flow.SPENDING, "400")
        self.book.budget.add_entry(date(2026, 12, 1), "Wages", "3,000")
        self.window = MainWindow(self.book)
        if self.window.survey_open:
            self.window.close_survey()
        self.window.resize(1900, 1000)
        self.window.show()
        self.app.processEvents()
        self.addCleanup(self.window.close)
        self.panel: BudgetPanel = present(self.window.panels).budget
        self.panel.fit_to(short=True, narrow=True)  # small, whatever the layout
        self.panel.show_money()
        self.money = self.panel.money

    def lines(self) -> dict[str, str]:
        rows = self.money.month.lines.rows()
        return {row.line.name: row.figures.text() for row in rows if isinstance(row, LineRow)}

    def status(self) -> str:
        return present(self.window._status).text()

    def grow(self) -> None:
        self.panel.fit_to(short=False, narrow=False)

    def test_money_opens_small_on_this_month(self) -> None:
        self.assertEqual(self.money.title.text(), "December 2026")
        self.assertTrue(self.money.switches["month"].isChecked())
        self.assertEqual(self.money.month.left.text(), "3,000.00 left")
        self.assertFalse(self.money.month.totals.isVisibleTo(self.panel), "small: no totals")
        self.assertFalse(self.money.month.lines.isVisibleTo(self.panel), "nor lines")
        self.assertEqual(
            self.lines(),
            {
                "Wages": "3,000.00 of 3,000.00 · 0.00 to come",
                "Groceries": "0.00 of 400.00 · 400.00 left",
            },
        )
        self.grow()
        self.assertTrue(self.money.month.totals.isVisibleTo(self.panel))
        self.assertTrue(self.money.month.lines.isVisibleTo(self.panel))
        self.assertEqual(
            self.money.month.totals.text(), "In 3,000.00 of 3,000.00 · Out 0.00 of 400.00"
        )

    def test_one_row_tall_the_row_for_money_shows_whole(self) -> None:
        from numbergoup.ui_qt.square.grid import MIN_ROW_HEIGHT

        self.panel.fit_to(short=True, narrow=False)
        self.panel.setFixedHeight(MIN_ROW_HEIGHT)
        self.app.processEvents()
        amount = self.money.month.amount
        bottom = amount.mapTo(self.panel, amount.rect().bottomLeft()).y()
        self.assertLess(bottom, self.panel.height(), "the field isn't cut off")

    def test_putting_money_in_and_out_from_the_month(self) -> None:
        self.grow()
        month = self.money.month
        month.category.setCurrentText("Groceries")
        QTest.keyClicks(month.amount, "450")
        QTest.keyClicks(month.note, "market")
        QTest.keyClick(month.note, Qt.Key.Key_Return)
        self.assertEqual((month.amount.text(), month.note.text()), ("", ""))
        self.assertEqual(self.lines()["Groceries"], "450.00 of 400.00 · 50.00 over")
        self.assertTrue(month.lines.rows()[1].bar.property("over"))  # type: ignore[attr-defined]
        self.assertEqual(month.left.text(), "2,550.00 left")
        self.assertEqual(month.category.currentText(), "Groceries", "still picked")
        (entry,) = [e for e in self.book.budget.month(MONDAY).entries if e.note]
        self.assertEqual(entry.day, MONDAY, "this month: on today")

    def test_an_amount_that_isnt_one_is_refused_and_what_was_typed_stays(self) -> None:
        month = self.money.month
        month.amount.setText("lots")
        month.add()
        self.assertIn("Write an amount", self.status())
        self.assertEqual(month.amount.text(), "lots")

    def test_with_nothing_planned_it_says_how_to_start(self) -> None:
        for category in self.book.budget.categories():
            self.book.budget.delete_category(category.id)
        self.book.budget.delete_entry(self.book.budget.month(MONDAY).entries[0].id)
        rows = self.money.month.lines.rows()
        self.assertEqual([r.text() for r in rows if isinstance(r, QLabel)], [NO_PLAN])
        self.assertFalse(self.money.month.amount.isEnabled())

    def test_the_entries_view_changes_and_deletes(self) -> None:
        self.money.switches["entries"].click()
        entries = self.money.entries
        (row,) = entries.entry_rows()
        self.assertEqual(row.text(), "Tue 1 Dec   +3,000.00   Wages")
        entries.change(row.entry, amount="3,100", note="with a bonus")
        (row,) = entries.entry_rows()
        self.assertEqual(row.text(), "Tue 1 Dec   +3,100.00   Wages · with a bonus")
        entries.change(row.entry, amount="nothing")
        self.assertIn("Write an amount", self.status())
        entries.delete(entries.entry_rows()[0].entry)
        self.assertEqual(entries.entry_rows(), [])
        self.assertEqual([r.text() for r in entries.list.rows()], [NO_ENTRIES])  # type: ignore[attr-defined]
        self.assertIn("Deleted 3,100.00 of Wages", self.status())

    def test_the_entries_menu_asks_and_changes_each_part(self) -> None:
        self.money.switches["entries"].click()
        entries = self.money.entries

        def entry() -> object:
            return entries.entry_rows()[0].entry

        def menu(item: str) -> None:
            with choosing(entries_module, item):
                entries.entry_menu(QPoint(0, 0), entry())  # type: ignore[arg-type]

        answers = [("2,900", True), ("a raise", True), ("ignored", False)]
        with mock.patch.object(QInputDialog, "getText", side_effect=answers):
            menu("Change the amount…")
            menu("Change the note…")
            menu("Change the note…")  # (cancelled: nothing changes)
        self.assertEqual(entries.entry_rows()[0].text(), "Tue 1 Dec   +2,900.00   Wages · a raise")
        with mock.patch.object(DatePicker, "ask", side_effect=[date(2026, 12, 3), None]):
            menu("Move to another day…")
            menu("Move to another day…")  # (closed without a day)
        self.assertEqual(entries.entry_rows()[0].text()[:9], "Thu 3 Dec")
        with mock.patch.object(QInputDialog, "getItem", return_value=("Groceries", True)) as ask:
            menu("Move to another category…")
        self.assertEqual(ask.call_args.args[3], ["Wages", "Groceries"])
        self.assertIn("Groceries", entries.entry_rows()[0].text())
        menu("Delete")
        self.assertEqual(entries.entry_rows(), [])

    def test_moving_an_entry_with_no_plan_asks_nothing(self) -> None:
        self.money.switches["entries"].click()
        entries = self.money.entries
        (row,) = entries.entry_rows()
        for category in self.book.budget.categories():
            self.book.budget.delete_category(category.id)
        with mock.patch.object(QInputDialog, "getItem") as ask:
            entries.ask_category(row.entry)
        ask.assert_not_called()

    def test_the_plan_menu_renames_replans_switches_and_deletes(self) -> None:
        self.money.switches["plan"].click()
        plan = self.money.plan

        def menu(name: str, item: str) -> None:
            category = next(r.category for r in plan.category_rows() if r.category.name == name)
            with choosing(plan_module, item):
                plan.category_menu(QPoint(0, 0), category)

        answers = [("Food", True), ("450", True)]
        with mock.patch.object(QInputDialog, "getText", side_effect=answers):
            menu("Groceries", "Rename…")
            menu("Food", "Change the amount…")
        menu("Food", "Make it income")
        texts = [row.text() for row in plan.list.rows()]  # type: ignore[attr-defined]
        self.assertIn("Food · 450.00 a month", texts)
        self.assertEqual(texts[0], "INCOME · 3,450.00 A MONTH")
        menu("Food", "Delete")
        self.assertIn("its entries stay", self.status())

    def test_the_plan_view_adds_changes_and_deletes_categories(self) -> None:
        self.money.switches["plan"].click()
        plan = self.money.plan
        QTest.keyClicks(plan.name, "Rent")
        QTest.keyClicks(plan.amount, "1,500")
        QTest.keyClick(plan.amount, Qt.Key.Key_Return)
        texts = [row.text() for row in plan.list.rows()]  # type: ignore[attr-defined]
        self.assertEqual(
            texts,
            [
                "INCOME · 3,000.00 A MONTH",
                "Wages · 3,000.00 a month",
                "SPENDING · 1,900.00 A MONTH",
                "Groceries · 400.00 a month",
                "Rent · 1,500.00 a month",
            ],
        )
        QTest.keyClicks(plan.name, "rent")
        plan.add()
        self.assertIn("already a category", self.status())
        self.assertEqual(plan.name.text(), "rent", "kept")
        wages = plan.category_rows()[0].category
        plan.change(wages, name="Pay", amount="3,200")
        plan.delete(next(r.category for r in plan.category_rows() if r.category.name == "Pay"))
        self.assertIn("its entries stay", self.status())
        self.money.switches["month"].click()
        self.assertEqual(self.lines()["Pay"], "3,000.00 · not in the plan")

    def test_the_arrows_turn_the_months(self) -> None:
        self.money.forward.click()
        self.assertEqual(self.money.title.text(), "January 2027")
        self.assertEqual(self.money.new_money_day(), date(2027, 1, 1))
        self.assertEqual(self.money.month.left.text(), "0.00 left")
        self.money.back.click()
        self.money.back.click()
        self.assertEqual(self.money.title.text(), "November 2026")
        self.money.go_this_month()
        self.assertEqual(self.money.new_money_day(), MONDAY)

    def test_money_from_elsewhere_shows_at_once(self) -> None:
        self.book.budget.add_entry(MONDAY, "Groceries", "40")  # as a sync would
        self.assertEqual(self.lines()["Groceries"], "40.00 of 400.00 · 360.00 left")
        self.panel.follow_today(date(2026, 11, 30))
        self.assertEqual(self.money.title.text(), "December 2026", "not following November")


if __name__ == "__main__":
    unittest.main()
