"""Tests for the Coffers panel's goals (Qt), run offscreen: cards, growth, and quick money."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from checks import present

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QApplication, QInputDialog, QLabel, QMessageBox
    from qt_fakes import choosing, qt_app

    from numbergoup.ui_qt.budget import goals as goals_module
    from numbergoup.ui_qt.budget.goal_dialog import NO_DAY, GoalDialog
    from numbergoup.ui_qt.budget.money_dialog import MoneyDialog
    from numbergoup.ui_qt.budget.panel import BudgetPanel
    from numbergoup.wording.budget import NO_GOALS
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from sealbox.keys import ScryptCost

from numbergoup.domain.budget import Flow
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book

CHEAP = ScryptCost(n=2**10)
THURSDAY = date(2026, 12, 10)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class GoalsPanelTests(unittest.TestCase):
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
        self.book = Book(database, clock=lambda: THURSDAY)
        self.book.budget.record(THURSDAY, Flow.INCOME, "Wages", "3200")
        self.book.budget.record(THURSDAY, Flow.SPENDING, "Food", "200")
        self.holiday = self.book.goals.add_goal("Holiday", "3000", date(2027, 6, 30))
        self.book.goals.put_towards(self.holiday.id, "1200")
        self.window = MainWindow(self.book)
        if self.window.survey_open:
            self.window.close_survey()
        self.window.resize(1900, 1000)
        self.window.show()
        self.app.processEvents()
        self.addCleanup(self.window.close)
        self.panel: BudgetPanel = present(self.window.panels).budget
        self.panel.fit_to(short=False, narrow=False)  # as if square, whatever the layout
        self.view = self.panel.goals

    def status(self) -> str:
        return present(self.window._status).text()

    def cards(self) -> dict[str, str]:
        return {c.name.text(): c.figures.text() for c in self.view.goal_cards()}

    def free(self) -> str:
        return self.view.strip.free.text()

    def test_it_opens_on_the_goals_and_the_month_s_growth(self) -> None:
        self.assertFalse(self.panel.showing_money)
        self.assertEqual(self.panel.switch_button.text(), "Money ›")
        (card,) = self.view.goal_cards()
        self.assertEqual(card.share.text(), "40%")
        self.assertEqual(
            card.figures.text(),
            "1,200.00 of 3,000.00  ·  1,800.00 to go · 257.15 a month to reach it by Jun 2027",
        )
        self.assertEqual(self.view.strip.month.text(), "DECEMBER")
        self.assertEqual(
            self.view.strip.figures.text(), "In 3,200.00 · Out 200.00 · To goals 1,200.00"
        )
        self.assertEqual(self.free(), "1,800.00")
        self.assertTrue(self.view.strip.send_button.isEnabled())

    def test_with_no_goals_it_says_how_to_start(self) -> None:
        self.book.goals.delete_goal(self.holiday.id)
        texts = [r.text() for r in self.view.cards.rows() if isinstance(r, QLabel)]
        self.assertEqual(texts, [NO_GOALS])
        self.assertFalse(self.view.strip.send_button.isEnabled(), "nowhere to send it")
        self.assertEqual(self.free(), "3,000.00", "its money is free again")

    def test_add_puts_money_towards_a_goal(self) -> None:
        (card,) = self.view.goal_cards()
        with mock.patch.object(QInputDialog, "getText", return_value=("300", True)) as ask:
            card.add_button.click()
        self.assertEqual(ask.call_args.args[1], "Put towards Holiday")
        self.assertEqual(self.view.goal_cards()[0].share.text(), "50%")
        self.assertEqual(self.free(), "1,500.00")
        self.assertIn("Put 300.00 towards Holiday", self.status())
        with mock.patch.object(QInputDialog, "getText", return_value=("lots", True)):
            self.view.goal_cards()[0].add_button.click()
        self.assertIn("Write an amount", self.status())
        with mock.patch.object(QInputDialog, "getText", return_value=("", False)):
            self.view.goal_cards()[0].add_button.click()  # cancelled: nothing put
        self.assertEqual(self.book.goals.progress()[0].saved, 150000)

    def test_send_to_goal_offers_what_s_free(self) -> None:
        self.book.goals.add_goal("Laptop", "1500")
        with (
            choosing(goals_module, "Laptop"),
            mock.patch.object(QInputDialog, "getText", return_value=("1,800.00", True)) as ask,
        ):
            self.view.strip.send_button.click()
        self.assertEqual(ask.call_args.kwargs["text"], "1,800.00", "all that's free")
        self.assertEqual(self.free(), "0.00")
        self.assertFalse(self.view.strip.send_button.isEnabled(), "nothing left to send")
        self.assertIn("Laptop", self.cards())
        self.assertTrue(self.cards()["Laptop"].startswith("1,800.00 of 1,500.00"))

    def test_a_reached_goal_says_so_and_goes_last(self) -> None:
        fund = self.book.goals.add_goal("Fund", "100")
        self.book.goals.put_towards(fund.id, "100")
        cards = self.view.goal_cards()
        self.assertEqual([c.name.text() for c in cards], ["Holiday", "Fund"])
        self.assertTrue(cards[1].property("reached"))
        self.assertTrue(cards[1].figures.text().endswith("Reached!"))

    def test_new_goal_window_sets_one(self) -> None:
        dialog = GoalDialog(self.panel.host)
        self.addCleanup(dialog.close)
        self.assertIn(NO_DAY, dialog.day_button.text())
        self.assertFalse(dialog.clear_button.isVisibleTo(dialog))
        dialog.name_field.setText("Laptop")
        dialog.target_field.setText("1500")
        dialog.set_due(date(2027, 3, 31))
        dialog.save()
        self.assertEqual(dialog.result(), dialog.DialogCode.Accepted)
        self.assertIn("375.00 a month to reach it by Mar 2027", self.cards()["Laptop"])

    def test_goal_window_keeps_what_was_typed_when_refused(self) -> None:
        dialog = GoalDialog(self.panel.host)
        self.addCleanup(dialog.close)
        dialog.name_field.setText("holiday")
        dialog.target_field.setText("10")
        dialog.save()
        self.assertIn("already a goal", self.status())
        self.assertNotEqual(dialog.result(), dialog.DialogCode.Accepted)
        self.assertEqual(dialog.name_field.text(), "holiday")

    def test_changing_a_goal_fills_the_window_and_saves(self) -> None:
        dialog = GoalDialog(self.panel.host, self.holiday)
        self.addCleanup(dialog.close)
        self.assertEqual((dialog.name_field.text(), dialog.target_field.text()),
                         ("Holiday", "3,000.00"))  # fmt: skip
        self.assertTrue(dialog.clear_button.isVisibleTo(dialog))
        dialog.name_field.setText("Japan")
        dialog.clear_button.click()
        dialog.save()
        self.assertEqual(self.cards(), {"Japan": "1,200.00 of 3,000.00  ·  1,800.00 to go"})

    def test_deleting_a_goal_asks_first(self) -> None:
        card = self.view.goal_cards()[0]
        with mock.patch.object(goals_module.QMessageBox, "question") as question:
            question.return_value = QMessageBox.StandardButton.No
            with choosing(goals_module, "Delete"):
                self.view.goal_menu(QPoint(0, 0), card.progress.goal)
            self.assertEqual(len(self.view.goal_cards()), 1, "kept")
            question.return_value = QMessageBox.StandardButton.Yes
            with choosing(goals_module, "Delete"):
                self.view.goal_menu(QPoint(0, 0), card.progress.goal)
        self.assertEqual(self.view.goal_cards(), [])
        self.assertIn("Deleted the goal “Holiday”", self.status())

    def test_quick_income_and_expense(self) -> None:
        dialog = MoneyDialog(self.panel.host, Flow.SPENDING)
        self.addCleanup(dialog.close)
        self.assertEqual([dialog.category.itemText(i) for i in range(dialog.category.count())],
                         ["Food"], "only what's planned as spending")  # fmt: skip
        dialog.category.setCurrentText("Petrol")
        dialog.amount.setText("60")
        dialog.add()
        self.assertEqual(dialog.result(), dialog.DialogCode.Accepted)
        self.assertEqual(self.free(), "1,740.00")
        self.assertIn("−60.00 Petrol", self.status())
        income = MoneyDialog(self.panel.host, Flow.INCOME)
        self.addCleanup(income.close)
        income.category.setCurrentText("Food")
        income.amount.setText("5")
        income.add()
        self.assertIn("planned as spending", self.status())
        self.assertNotEqual(income.result(), income.DialogCode.Accepted)

    def test_money_and_back(self) -> None:
        self.panel.switch_button.click()
        self.assertTrue(self.panel.showing_money)
        self.assertEqual(self.panel.switch_button.text(), "‹ Goals")
        self.assertFalse(self.panel.new_goal_button.isVisibleTo(self.panel))
        self.assertEqual(self.panel.money.title.text(), "December 2026")
        self.panel.switch_button.click()
        self.assertFalse(self.panel.showing_money)
        self.assertTrue(self.panel.new_goal_button.isVisibleTo(self.panel))

    def test_one_row_tall_a_goal_shows_whole_above_one_line_of_growth(self) -> None:
        from numbergoup.ui_qt.square.grid import MIN_ROW_HEIGHT

        self.panel.fit_to(short=True, narrow=False)
        self.panel.setFixedHeight(MIN_ROW_HEIGHT)
        self.app.processEvents()
        card = self.view.goal_cards()[0]
        self.assertFalse(card.figures.isVisibleTo(self.panel), "figures give way")
        self.assertIn(card.figures.text(), card.toolTip(), "and show on hovering")
        self.assertFalse(self.view.strip.month.isVisibleTo(self.panel))
        self.assertLessEqual(card.sizeHint().height(), self.view.cards.viewport().height())
        strip = self.view.strip
        for button in (strip.send_button, strip.income_button, strip.expense_button):
            with self.subTest(button.text()):
                self.assertGreaterEqual(button.height(), button.sizeHint().height(), "not cut")
        self.panel.fit_to(short=False, narrow=False)
        self.assertTrue(card.figures.isVisibleTo(self.panel), "back when there's room")

    def test_narrow_it_uses_short_words(self) -> None:
        self.panel.fit_to(short=True, narrow=True)
        strip = self.view.strip
        self.assertEqual(
            (strip.send_button.text(), strip.income_button.text(), strip.expense_button.text()),
            ("Send ▾", "+ In", "+ Out"),
        )
        self.assertFalse(strip.figures.isVisibleTo(self.panel))

    def test_money_from_elsewhere_shows_at_once(self) -> None:
        self.book.goals.put_towards(self.holiday.id, "300")  # as a sync would
        self.assertEqual(self.view.goal_cards()[0].share.text(), "50%")


if __name__ == "__main__":
    unittest.main()
