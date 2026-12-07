"""Tests for the Budget panel in the Town Square (Qt), run offscreen."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

from checks import present

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QLabel
    from qt_fakes import qt_app

    from numbergoup.ui_qt.budget.entries import NO_ENTRIES
    from numbergoup.ui_qt.budget.month import NO_PLAN
    from numbergoup.ui_qt.budget.panel import BudgetPanel
    from numbergoup.ui_qt.budget.rows import LineRow
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from sealbox.keys import ScryptCost

from numbergoup.domain.budget import Flow
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.square.layout import Size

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

    def lines(self) -> dict[str, str]:
        rows = self.panel.month.lines.rows()
        return {row.line.name: row.figures.text() for row in rows if isinstance(row, LineRow)}

    def status(self) -> str:
        return present(self.window._status).text()

    def grow(self) -> None:
        self.window.set_unlocked(True)
        present(self.window.square_layout.arranger).choose_size("budget", Size.SQUARE)
        self.window.set_unlocked(False)

    def test_it_opens_small_on_this_month(self) -> None:
        self.assertTrue(present(self.window.panels).grid.slots["budget"].isVisible())
        self.assertEqual(self.panel.title.text(), "December 2026")
        self.assertTrue(self.panel.switches["month"].isChecked())
        self.assertEqual(self.panel.month.left.text(), "3,000.00 left")
        self.assertFalse(self.panel.month.totals.isVisibleTo(self.panel), "small: no totals")
        self.assertEqual(
            self.lines(),
            {
                "Wages": "3,000.00 of 3,000.00 · 0.00 to come",
                "Groceries": "0.00 of 400.00 · 400.00 left",
            },
        )
        self.grow()
        self.assertTrue(self.panel.month.totals.isVisibleTo(self.panel))
        self.assertEqual(
            self.panel.month.totals.text(), "In 3,000.00 of 3,000.00 · Out 0.00 of 400.00"
        )

    def test_putting_money_in_and_out_from_the_month(self) -> None:
        self.grow()
        month = self.panel.month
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
        month = self.panel.month
        month.amount.setText("lots")
        month.add()
        self.assertIn("Write an amount", self.status())
        self.assertEqual(month.amount.text(), "lots")

    def test_with_nothing_planned_it_says_how_to_start(self) -> None:
        for category in self.book.budget.categories():
            self.book.budget.delete_category(category.id)
        self.book.budget.delete_entry(self.book.budget.month(MONDAY).entries[0].id)
        rows = self.panel.month.lines.rows()
        self.assertEqual([r.text() for r in rows if isinstance(r, QLabel)], [NO_PLAN])
        self.assertFalse(self.panel.month.amount.isEnabled())

    def test_the_entries_view_changes_and_deletes(self) -> None:
        self.panel.switches["entries"].click()
        entries = self.panel.entries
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

    def test_the_plan_view_adds_changes_and_deletes_categories(self) -> None:
        self.panel.switches["plan"].click()
        plan = self.panel.plan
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
        self.panel.switches["month"].click()
        self.assertEqual(self.lines()["Pay"], "3,000.00 · not in the plan")

    def test_the_arrows_turn_the_months(self) -> None:
        self.panel.forward.click()
        self.assertEqual(self.panel.title.text(), "January 2027")
        self.assertEqual(self.panel.new_money_day(), date(2027, 1, 1))
        self.assertEqual(self.panel.month.left.text(), "0.00 left")
        self.panel.back.click()
        self.panel.back.click()
        self.assertEqual(self.panel.title.text(), "November 2026")
        self.panel.go_this_month()
        self.assertEqual(self.panel.new_money_day(), MONDAY)

    def test_money_from_elsewhere_shows_at_once(self) -> None:
        self.book.budget.add_entry(MONDAY, "Groceries", "40")  # as a sync would
        self.assertEqual(self.lines()["Groceries"], "40.00 of 400.00 · 360.00 left")
        self.panel.follow_today(date(2026, 11, 30))
        self.assertEqual(self.panel.title.text(), "December 2026", "not following November")


if __name__ == "__main__":
    unittest.main()
