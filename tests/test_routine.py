"""Tests for the routine survey's service: its questions, ideas and answers."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.catalogue import CATALOGUE, catalogue_uid, parse_catalogue
from numbergoup.domain.categories import Category
from numbergoup.domain.constants import DATABASE_NAME
from numbergoup.domain.errors import UserError
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.routine import (
    CHALLENGING,
    DEFAULT_WEEKDAY,
    EVERY_DAY,
    MONTHLY,
    NOW_AND_THEN,
    QUESTIONS,
    WEEKLY,
    WOULD_LIKE,
    YEARLY,
    Plan,
    default_dated,
    describe_start,
    first_due,
    question,
)
from numbergoup.domain.schedule import EVERY_DAY as DAILY
from numbergoup.domain.skills import Skill
from numbergoup.domain.tasks import Task
from numbergoup.service.book import Book
from numbergoup.service.routine import Added, Answer, mark_survey_due
from numbergoup.storage.database import Database

TODAY = date(2026, 11, 30)
MONDAY, THURSDAY = 1, 1 << 3


class QuestionTests(unittest.TestCase):
    def test_the_seven_questions_in_order(self) -> None:
        self.assertEqual(
            [q.prompt for q in QUESTIONS],
            [
                "What are the tasks that you do every day?",
                "What are some tasks that you would like to do every day?",
                "What things do you like to get done every week?",
                "What things come round once a month?",
                "What do you need to do once a year?",
                "What are things you like to do occasionally?",
                "What things do you find challenging to do?",
            ],
        )
        self.assertIs(question("weekly"), WEEKLY)
        self.assertIs(question("yearly"), YEARLY)
        with self.assertRaises(ValueError):
            question("fortnightly")
        self.assertIn("first due a year from today", YEARLY.hint, "says what today's date means")
        self.assertIn("birthdays", YEARLY.hint)
        self.assertIn("add tasks any time", EVERY_DAY.hint)

    def test_the_default_tasks_file(self) -> None:
        self.assertTrue(all(item.question in {q.key for q in QUESTIONS} for item in CATALOGUE))
        parsed = parse_catalogue("[weekly]\n*u housework DEX CON @Thu Wash the windows\n")
        self.assertEqual(len(parsed), 1)
        item = parsed[0]
        self.assertEqual(
            (item.title, item.rarity, item.category, item.skills, item.starter, item.weekday),
            ("Wash the windows", Rarity.UNCOMMON, Category.HOUSEWORK,
             (Skill.DEXTERITY, Skill.CONSTITUTION), True, THURSDAY),
        )  # fmt: skip
        for bad in ("c housework DEX Too early", "[fortnightly]\nc housework DEX Nope",
                    "[weekly]\nc housework DEX"):  # fmt: skip
            with self.assertRaises(ValueError, msg=bad):
                parse_catalogue(bad)

    def test_usual_days_of_the_month_and_dates_of_the_year(self) -> None:
        rent, tax, gutters = parse_catalogue(
            "[monthly]\nu money INT @1 Pay the rent\n"
            "[yearly]\nr money INT @31Oct Do the tax\nu maintenance DEX Clean the gutters\n"
        )
        self.assertEqual((rent.dated, tax.dated, gutters.dated), ((1, 0), (31, 10), (0, 0)))
        self.assertEqual(rent.title, "Pay the rent")
        for bad in ("[monthly]\nu money INT @32 No such day",
                    "[monthly]\nu money INT @1Jan A date for a monthly task",
                    "[yearly]\nu money INT @1 A day of the month for a yearly task",
                    "[yearly]\nu money INT @31Apr No 31 April",
                    "[yearly]\nu money INT @1Foo No such month",
                    "[weekly]\nu money INT @1 A date for a weekly task",
                    "[monthly]\nu money INT @15"):  # fmt: skip
            with self.assertRaises(ValueError, msg=bad):
                parse_catalogue(bad)

    def test_the_catalogue_has_monthly_and_yearly_ideas_with_their_usual_days(self) -> None:
        by_title = {item.title: item for item in CATALOGUE}
        self.assertEqual(by_title["Pay the rent or mortgage"].dated, (1, 0))
        self.assertEqual(by_title["Review the month's budget"].dated, (31, 0), "the last day")
        self.assertEqual(by_title["Do your tax return"].dated, (31, 10), "Australia's")
        self.assertEqual(by_title["Celebrate your anniversary"].dated, (0, 0), "yours to pick")
        for item in CATALOGUE:
            plan = question(item.question).plan
            if item.dated[0]:
                self.assertEqual(plan, Plan.YEARLY if item.dated[1] else Plan.MONTHLY)
        self.assertEqual(len({i.title.casefold() for i in CATALOGUE}), len(CATALOGUE))

    def test_a_new_dated_answer_starts_on_today_and_is_first_due_after_it(self) -> None:
        today = date(2026, 12, 16)
        self.assertEqual(default_dated(Plan.MONTHLY, today), (16, 0))
        self.assertEqual(default_dated(Plan.YEARLY, today), (16, 12))
        self.assertEqual(default_dated(Plan.WEEKLY, today), (0, 0))
        self.assertEqual(first_due((16, 12), today), date(2027, 12, 16), "a year from today")
        self.assertEqual(first_due((16, 0), today), date(2027, 1, 16))
        self.assertEqual(first_due((29, 2), date(2028, 2, 29)), date(2029, 2, 28))
        self.assertEqual(describe_start((16, 12), today), "Yearly on 16 Dec · first 16 Dec 2027")
        self.assertEqual(describe_start((31, 0), today), "Monthly on the 31st · first 31 Dec 2026")


class RoutineTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.database = Database(Path(self._dir.name) / DATABASE_NAME)
        self.book = Book(self.database, clock=lambda: TODAY)
        self.addCleanup(self.book.close)
        self.routine = self.book.routine
        self.changes: list[str] = []
        self.book.subscribe(self.changes.append)

    def task(self, title: str) -> Task:
        return self.book.tasks.find(title)[0].task

    def test_a_new_profile_has_no_tasks_and_every_idea_free(self) -> None:
        self.assertEqual(self.book.tasks.states(), [])
        self.assertFalse(self.routine.due, "only a profile made in the app starts with it")
        ideas = self.routine.ideas(EVERY_DAY.key)
        self.assertTrue(ideas)
        self.assertFalse(any(idea.taken for idea in ideas))
        self.assertTrue(all(idea.item.question == EVERY_DAY.key for idea in ideas))

    def test_each_question_schedules_its_answers(self) -> None:
        self.routine.answer(EVERY_DAY.key, [Answer("Make the bed"), Answer("Feed the chooks")])
        self.routine.answer(WOULD_LIKE.key, [Answer("Practise the ukulele")])
        self.routine.answer(WEEKLY.key, [Answer("Do the laundry"), Answer("Mow the verge", MONDAY),
                                         Answer("Bins night")])  # fmt: skip
        self.routine.answer(NOW_AND_THEN.key, [Answer("Visit the markets")])
        self.routine.answer(CHALLENGING.key, [Answer("Do the tax return")])

        bed, chooks = self.task("Make the bed"), self.task("Feed the chooks")
        self.assertEqual((bed.weekdays, bed.starred, bed.rarity), (DAILY, True, Rarity.COMMON))
        self.assertEqual((chooks.weekdays, chooks.rarity), (DAILY, Rarity.COMMON))
        self.assertEqual(self.task("Practise the ukulele").rarity, Rarity.UNCOMMON)
        self.assertEqual(self.task("Do the laundry").weekdays, MONDAY, "its usual day")
        self.assertEqual(self.task("Mow the verge").weekdays, MONDAY, "the day picked")
        self.assertEqual(self.task("Bins night").weekdays, DEFAULT_WEEKDAY)
        self.assertFalse(self.task("Bins night").starred)
        markets = self.task("Visit the markets")
        self.assertEqual((markets.weekdays, markets.starred), (0, False))
        tax = self.task("Do the tax return")
        self.assertEqual((tax.weekdays, tax.starred, tax.rarity), (0, True, Rarity.RARE))

        daily = [state.task.title for state in self.book.tasks.daily()]
        self.assertEqual(daily[:3], ["Feed the chooks", "Make the bed", "Practise the ukulele"])
        self.assertIn("Do the tax return", daily)
        self.assertNotIn("Visit the markets", daily)
        duties = {duty.task.title for duty in self.book.tasks.weekly_duties()}
        self.assertEqual(duties, {"Do the laundry", "Mow the verge", "Bins night"})
        challenges = [state.task.title for state in self.book.challenges.today()]
        self.assertEqual(challenges, ["Visit the markets"], "now-and-then tasks are dealt")

    def test_monthly_and_yearly_answers_get_their_day_or_date(self) -> None:
        self.routine.answer(MONTHLY.key, [Answer("Pay the rent or mortgage"),
                                          Answer("Pay the phone bill", dated=(20, 0)),
                                          Answer("Water the cactus")])  # fmt: skip
        self.routine.answer(YEARLY.key, [Answer("Do your tax return"),
                                         Answer("Mum's birthday", dated=(3, 3)),
                                         Answer("Renew the car registration")])  # fmt: skip
        rent, phone = self.task("Pay the rent or mortgage"), self.task("Pay the phone bill")
        self.assertEqual((rent.month_day, rent.month, rent.weekdays), (1, 0, 0), "its usual day")
        self.assertEqual((phone.month_day, phone.month), (20, 0), "the day picked")
        cactus = self.task("Water the cactus")
        self.assertEqual((cactus.month_day, cactus.month), (TODAY.day, 0), "today's day")
        self.assertEqual((cactus.rarity, cactus.starred), (Rarity.UNCOMMON, False))
        tax, mum = self.task("Do your tax return"), self.task("Mum's birthday")
        self.assertEqual(((tax.month_day, tax.month), (mum.month_day, mum.month)),
                         ((31, 10), (3, 3)))  # fmt: skip
        self.assertEqual(mum.rarity, Rarity.RARE)
        rego = self.task("Renew the car registration")
        self.assertEqual((rego.month_day, rego.month), (30, 11), "today's date, every year")
        self.assertEqual(rego.due_from, TODAY + timedelta(days=1))
        self.assertEqual(self.book.tasks.due_today(), [], "nothing falls due as it's added")
        self.assertEqual(self.book.tasks.monthly_tasks(), [], "first due next month")
        self.assertEqual(self.book.tasks.yearly_tasks(), [], "this year's dates have gone")
        self.assertEqual(self.book.challenges.today(), [], "dated tasks aren't dealt")

    def test_the_usual_day_of_an_answer(self) -> None:
        self.assertEqual(self.routine.usual(MONTHLY.key, "Pay the bills"),
                         Answer("Pay the bills", dated=(15, 0)))  # fmt: skip
        self.assertEqual(self.routine.usual(YEARLY.key, "Pay the bills").dated, (30, 11),
                         "a monthly default asked for yearly starts today")  # fmt: skip
        self.assertEqual(self.routine.usual(WEEKLY.key, "Do the laundry").weekdays, MONDAY)
        self.assertEqual(self.routine.usual(WEEKLY.key, "Bins night").weekdays, DEFAULT_WEEKDAY)
        self.assertEqual(self.routine.usual(NOW_AND_THEN.key, "Pay the bills"),
                         Answer("Pay the bills"))  # fmt: skip

    def test_a_dated_answer_that_does_not_fit_adds_nothing(self) -> None:
        bad = ((MONTHLY.key, (32, 0)), (MONTHLY.key, (3, 3)), (YEARLY.key, (31, 4)),
               (YEARLY.key, (1, 13)), (YEARLY.key, (5, 0)))  # fmt: skip
        for key, dated in bad:
            with self.assertRaises(UserError, msg=str(dated)):
                fine = Answer("Fine", dated=(1, 1) if key == YEARLY.key else (1, 0))
                self.routine.answer(key, [fine, Answer("Bad", dated=dated)])
        self.assertEqual(self.book.tasks.states(), [])

    def test_a_deleted_dated_default_comes_back_on_its_new_schedule(self) -> None:
        self.routine.answer(MONTHLY.key, [Answer("Pay the bills")])
        bills = self.task("Pay the bills")
        self.book.tasks.delete(bills.id)
        back = self.routine.answer(EVERY_DAY.key, [Answer("Pay the bills")]).added[0]
        self.assertEqual(back.id, bills.id)
        self.assertEqual((back.weekdays, back.month_day, back.month, back.due_from),
                         (DAILY, 0, 0, None), "daily now, not monthly as well")  # fmt: skip
        self.book.tasks.delete(bills.id)
        again = self.routine.answer(YEARLY.key, [Answer("Pay the bills", dated=(1, 7))]).added[0]
        self.assertEqual((again.weekdays, again.month_day, again.month), (0, 1, 7))
        self.assertEqual(again.due_from, TODAY + timedelta(days=1))

    def test_a_default_task_keeps_its_own_details_and_fixed_uid(self) -> None:
        self.routine.answer(CHALLENGING.key, [Answer("  go for a RUN ")])
        run = self.task("Go for a run")
        self.assertEqual(run.title, "Go for a run", "the default's own spelling")
        self.assertEqual((run.rarity, run.skills, run.category),
                         (Rarity.RARE, (Skill.STRENGTH,), Category.FITNESS))  # fmt: skip
        uid = self.database.connection.execute(
            "SELECT uid FROM tasks WHERE id = ?", (run.id,)
        ).fetchone()[0]
        self.assertEqual(uid, catalogue_uid("Go for a run"), "the same on every device")
        typed = self.routine.answer(EVERY_DAY.key, [Answer("Walk to the station")]).added[0]
        self.assertEqual(typed.skills, (Skill.STRENGTH,), "stats guessed from the title")

    def test_only_new_tasks_are_added(self) -> None:
        answers = [Answer("Make the bed"), Answer("make  the BED"), Answer("Feed the chooks")]
        first = self.routine.answer(EVERY_DAY.key, answers)
        self.assertEqual([task.title for task in first.added], ["Make the bed", "Feed the chooks"])
        self.assertEqual(self.changes.count("tasks"), 1, "one refresh for the lot")
        again = self.routine.answer(
            WEEKLY.key, [Answer("Feed the Chooks"), Answer("Do the laundry")]
        )
        self.assertEqual([task.title for task in again.added], ["Do the laundry"])
        self.assertEqual(again.already, ("Feed the Chooks",))
        self.assertEqual(self.task("Feed the chooks").weekdays, DAILY, "left as it was")
        self.assertEqual(again.summary(), "Added 1 task (1 you already had).")
        self.assertTrue(self.routine.has("FEED the chooks"))
        taken = {idea.title for idea in self.routine.ideas(EVERY_DAY.key) if idea.taken}
        self.assertEqual(taken, {"Make the bed"})
        nothing = self.routine.answer(EVERY_DAY.key, [Answer("Make the bed")])
        self.assertEqual(nothing.summary(), "No new tasks: you already had 1.")
        self.assertEqual(self.changes.count("tasks"), 2, "nothing added, no refresh")

    def test_a_deleted_default_comes_back_with_its_history(self) -> None:
        self.routine.answer(NOW_AND_THEN.key, [Answer("Wash the car")])
        car = self.task("Wash the car")
        self.book.tasks.log(car.id)
        self.book.tasks.delete(car.id)
        self.assertFalse(self.routine.has("Wash the car"))
        back = self.routine.answer(WEEKLY.key, [Answer("Wash the car", THURSDAY)]).added[0]
        self.assertEqual(back.id, car.id)
        state = self.book.tasks.find("Wash the car")[0]
        self.assertEqual((state.task.weekdays, state.times_logged), (THURSDAY, 1))

    def test_bad_answers_add_nothing(self) -> None:
        for answers in ([Answer("Fine"), Answer("   ")], [Answer("Fine"), Answer("x" * 500)],
                        [Answer("Fine", DAILY)]):  # fmt: skip
            with self.assertRaises(UserError):
                self.routine.answer(WEEKLY.key, answers)
        self.assertEqual(self.book.tasks.states(), [])
        with self.assertRaises(ValueError):
            self.routine.answer("fortnightly", [Answer("Fine")])

    def test_skipping_gives_starters_only_to_an_empty_profile(self) -> None:
        added = self.routine.skip()
        starters = {item.title for item in CATALOGUE if item.starter}
        self.assertEqual({task.title for task in added.added}, starters)
        self.assertFalse(self.routine.due)
        daily = {state.task.title for state in self.book.tasks.daily()}
        self.assertEqual(daily, starters, "something to do straight away")
        self.assertEqual(self.routine.skip(), Added(), "nothing more the second time")

    def test_skipping_with_tasks_already_adds_nothing(self) -> None:
        self.routine.answer(EVERY_DAY.key, [Answer("Feed the chooks")])
        self.assertEqual(self.routine.skip().added, ())
        self.assertEqual(len(self.book.tasks.states()), 1)


class SurveyDueTests(unittest.TestCase):
    def test_a_profile_marked_new_starts_with_the_survey_until_finished(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / DATABASE_NAME
            database = Database(path)
            mark_survey_due(database)
            book = Book(database)
            try:
                self.assertTrue(book.routine.due)
                book.routine.finish()
                self.assertFalse(book.routine.due)
            finally:
                book.close()
            book = Book(Database(path))
            try:
                self.assertFalse(book.routine.due, "remembered")
            finally:
                book.close()


if __name__ == "__main__":
    unittest.main()
