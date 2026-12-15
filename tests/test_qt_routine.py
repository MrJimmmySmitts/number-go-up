"""Tests for the routine survey's page and the Town Square's Add tasks panel, run offscreen."""

from __future__ import annotations

import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QPushButton
    from qt_fakes import qt_app
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from checks import present
from sealbox.keys import ScryptCost

from numbergoup.catalogue import CATALOGUE
from numbergoup.domain.routine import CHALLENGING, MONTHLY, QUESTIONS, YEARLY, describe_start
from numbergoup.domain.schedule import EVERY_DAY
from numbergoup.palette import Background, Highlight
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.service.routine import Answer, mark_survey_due

CHEAP = ScryptCost(n=2**10)
FRIDAY = 1 << 4


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class SurveyTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)  # last: after the window has closed
        self.store = ProfileStore(Path(self._dir.name), cost=CHEAP)

    def open(self, *, new: bool) -> None:
        from numbergoup.ui_qt.app import MainWindow

        database, _ = self.store.create("Jim", "correct horse")
        if new:
            mark_survey_due(database)
        self.book = Book(database)
        self.window = MainWindow(self.book)
        self.window.resize(1440, 900)
        self.window.show()
        self.addCleanup(self.close)
        self.settle()
        self.page = present(self.window.pages).survey

    def close(self) -> None:
        if self.window.isVisible():
            self.window.close()

    def settle(self, seconds: float = 0.05) -> None:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.app.processEvents()
            time.sleep(0.005)

    def status(self) -> str:
        return present(self.window._status).text()

    def titles(self) -> set[str]:
        return {state.task.title for state in self.book.tasks.states()}

    def answer(self, text: str) -> None:
        self.page.entry.setText(text)
        QTest.keyClick(self.page.entry, Qt.Key.Key_Return)

    def idea(self, title: str) -> QPushButton:
        self.settle()  # buttons for a new question show once the event loop has run
        return next(
            b
            for b in self.page.findChildren(QPushButton)
            if b.isVisible() and b.text().endswith(title)
        )

    # ----- a new profile -----

    def test_a_new_profile_opens_on_the_survey_and_can_go_all_the_way(self) -> None:
        self.open(new=True)
        self.assertTrue(self.window.survey_open)
        self.assertTrue(self.page.first_run)
        self.assertTrue(self.page.welcome.isVisible())
        self.assertFalse(self.page.back_to_square.isVisible(), "answer or skip, on a new profile")
        self.assertTrue(self.page.skip.isVisible())
        self.assertEqual(self.page.step.text(), "Question 1 of 7")
        self.assertEqual(self.page.prompt.text(), QUESTIONS[0].prompt)
        QTest.keyClick(self.page, Qt.Key.Key_Escape)
        self.assertTrue(self.window.survey_open, "Esc doesn't skip it by accident")

        self.idea("Make the bed").click()
        self.answer("Feed the chooks")
        self.assertEqual([a.title for a in self.page.answers.answers()],
                         ["Make the bed", "Feed the chooks"])  # fmt: skip
        self.idea("Make the bed").click()  # changed my mind
        self.idea("Do the dishes").click()
        self.page.next.click()
        self.assertEqual(self.titles(), {"Do the dishes", "Feed the chooks"})
        self.assertEqual(self.page.step.text(), "Question 2 of 7")
        self.assertTrue(self.page.back.isVisible())

        self.page.back.click()
        self.assertFalse(self.idea("Do the dishes").isEnabled(), "already yours")
        self.assertEqual(self.page.answers.answers(), [])
        for _ in range(5):
            self.page.next.click()
        self.assertEqual(self.page.prompt.text(), QUESTIONS[5].prompt)
        self.page.next.click()
        self.assertEqual(self.page.next.text(), "Finish")
        self.answer("Ring the bank")
        self.page.next.click()
        self.settle()
        self.assertFalse(self.window.survey_open, "back to the Town Square")
        self.assertFalse(self.book.routine.due)
        self.assertIn("Added", self.status())
        self.assertIn("Ring the bank", self.titles())

    def test_a_weekly_answer_gets_a_day(self) -> None:
        self.open(new=True)
        for _ in range(2):
            self.page.next.click()
        self.assertEqual(self.page.prompt.text(), QUESTIONS[2].prompt)
        self.idea("Do the laundry").click()
        self.answer("Bins night")
        laundry, bins = self.page.answers.rows
        self.assertEqual(present(laundry.day_button).text(), "Every Mon", "its usual day")
        self.assertEqual(present(bins.day_button).text(), "Every Sat")
        bins.set_day(FRIDAY)
        self.assertEqual(present(bins.day_button).text(), "Every Fri")
        self.page.next.click()
        tasks = {state.task.title: state.task for state in self.book.tasks.states()}
        self.assertEqual((tasks["Do the laundry"].weekdays, tasks["Bins night"].weekdays),
                         (1, FRIDAY))  # fmt: skip

    def test_monthly_and_yearly_answers_get_a_day_or_a_date(self) -> None:
        from numbergoup.ui_qt.routine import answers

        self.open(new=True)
        today = self.book.today()
        for _ in range(3):
            self.page.next.click()
        self.assertEqual(self.page.prompt.text(), MONTHLY.prompt)
        self.idea("Pay the rent or mortgage").click()
        self.answer("Pay the phone bill")
        rent, phone = self.page.answers.rows
        self.assertIsNone(rent.day_button, "no weekday for a monthly task")
        self.assertEqual(present(rent.date_button).text(), describe_start((1, 0), today))
        self.assertTrue(present(rent.date_button).text().startswith("Monthly on the 1st · first"))
        self.assertEqual(phone.dated, (today.day, 0), "today's day of the month")
        with mock.patch.object(answers, "pick_dated", return_value=None):
            present(phone.date_button).click()  # cancelled: nothing changes
        self.assertEqual(phone.dated, (today.day, 0))
        with mock.patch.object(answers, "pick_dated", return_value=(20, 0)) as pick:
            present(phone.date_button).click()
        self.assertEqual(pick.call_args.kwargs, {"yearly": False, "current": (today.day, 0)})
        self.assertIn("Monthly on the 20th", present(phone.date_button).text())
        self.page.next.click()
        tasks = {state.task.title: state.task for state in self.book.tasks.states()}
        self.assertEqual((tasks["Pay the rent or mortgage"].month_day,
                          tasks["Pay the phone bill"].month_day), (1, 20))  # fmt: skip

        self.assertEqual(self.page.prompt.text(), YEARLY.prompt)
        self.answer("Mum's birthday")
        (birthday,) = self.page.answers.rows
        label = present(birthday.date_button).text()
        self.assertIn(f"first {today.day}", label, "clear it's first due a year from today")
        self.assertIn(str(today.year + 1), label)
        with mock.patch.object(answers, "pick_dated", return_value=(3, 3)) as pick:
            present(birthday.date_button).click()
        self.assertTrue(pick.call_args.kwargs["yearly"])
        self.assertTrue(present(birthday.date_button).text().startswith("Yearly on 3 Mar"))
        self.page.next.click()
        mum = next(s.task for s in self.book.tasks.states() if s.task.title == "Mum's birthday")
        self.assertEqual((mum.month_day, mum.month, mum.weekdays), (3, 3, 0))

    def test_skipping_keeps_the_page_and_gives_starters_if_there_is_nothing(self) -> None:
        self.open(new=True)
        self.page.skip.click()
        self.settle()
        self.assertFalse(self.window.survey_open)
        self.assertFalse(self.book.routine.due)
        self.assertEqual(self.titles(), {item.title for item in CATALOGUE if item.starter})
        self.assertIn("Add more any time", self.status())

    def test_skipping_after_answering_keeps_just_the_answers(self) -> None:
        self.open(new=True)
        self.answer("Feed the chooks")
        self.page.skip.click()
        self.assertEqual(self.titles(), {"Feed the chooks"})

    def test_typing_something_you_have_says_so(self) -> None:
        self.open(new=True)
        self.answer("Feed the chooks")
        self.answer("feed the CHOOKS")
        self.assertEqual(len(self.page.answers.rows), 1)
        self.assertIn("already in your answers", self.status())
        self.page.next.click()
        self.page.back.click()
        self.answer("Feed the chooks")
        self.assertEqual(self.page.answers.rows, [])
        self.assertIn("already have", self.status())

    def test_a_failed_save_stays_on_the_question(self) -> None:
        self.open(new=True)
        self.answer("Feed the chooks")
        with mock.patch.object(self.book.routine, "answer", side_effect=OSError("disk full")):
            self.page.next.click()
        self.assertEqual(self.page.step.text(), "Question 1 of 7")
        self.assertIn("disk full", self.status())
        self.assertEqual(len(self.page.answers.rows), 1, "nothing lost")

    # ----- later, from the Bounty Board's tools -----

    def test_an_existing_profile_opens_on_the_town_square(self) -> None:
        self.open(new=False)
        self.assertFalse(self.window.survey_open)
        tools = present(self.window.panels).board.tools
        self.assertTrue(tools.survey.isVisible())
        self.assertIn("Search all 0 tasks", tools.search.toolTip())

    def test_the_tools_run_the_whole_survey_or_one_question(self) -> None:
        self.open(new=False)
        board = present(self.window.panels).board
        board.tools.survey.click()
        self.assertTrue(self.window.survey_open)
        self.assertFalse(self.page.first_run)
        self.assertTrue(self.page.back_to_square.isVisible())
        self.assertFalse(self.page.welcome.isVisible())
        QTest.keyClick(self.page, Qt.Key.Key_Escape)
        self.assertFalse(self.window.survey_open, "Esc goes back")

        menu = present(board.tools.one.menu())
        labels = [action.text() for action in menu.actions()]
        self.assertEqual(labels, [q.label for q in QUESTIONS])
        menu.actions()[QUESTIONS.index(CHALLENGING)].trigger()
        self.assertTrue(self.window.survey_open)
        self.assertEqual(self.page.prompt.text(), CHALLENGING.prompt)
        self.assertEqual(self.page.title.text(), CHALLENGING.label)
        self.assertEqual(self.page.step.text(), "")
        self.assertFalse(self.page.skip.isVisible())
        self.assertEqual(self.page.next.text(), "Add these")
        self.idea("Go for a run").click()
        self.page.next.click()
        self.settle()
        self.assertFalse(self.window.survey_open)
        run = self.book.tasks.find("Go for a run")[0].task
        self.assertTrue(run.starred)
        self.assertIn("Search all 1 task,", board.tools.search.toolTip())
        self.assertIn("Go for a run", [c.task.title for c in board.tasks.cards()])

    def test_switching_theme_keeps_a_new_profile_on_the_survey(self) -> None:
        self.open(new=True)
        self.window.set_theme(Background.ABYSS, Highlight.ARCANE)
        self.settle()
        self.assertTrue(self.window.survey_open)
        self.assertTrue(present(self.window.pages).survey.first_run)

    def test_daily_tasks_points_to_the_survey_when_empty(self) -> None:
        from numbergoup.ui_qt.bounty.quest_column import NONE_YET
        from numbergoup.ui_qt.bounty.task_list import NO_DAILY

        self.open(new=False)
        texts = [w.text() for w in self.window.findChildren(type(self.page.title))]
        self.assertIn(NO_DAILY, texts)
        self.assertIn(NONE_YET, texts)
        board = present(self.window.panels).board
        self.book.routine.answer("every_day", [Answer("Feed the chooks")])
        self.settle()
        daily = [card.task for card in board.cards()]
        self.assertEqual([(t.title, t.weekdays) for t in daily], [("Feed the chooks", EVERY_DAY)])


if __name__ == "__main__":
    unittest.main()
