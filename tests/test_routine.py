"""Tests for the routine survey's service: its questions, ideas and answers."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date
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
    NOW_AND_THEN,
    QUESTIONS,
    WEEKLY,
    WOULD_LIKE,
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
    def test_the_five_questions_in_order(self) -> None:
        self.assertEqual(
            [q.prompt for q in QUESTIONS],
            [
                "What are the tasks that you do every day?",
                "What are some tasks that you would like to do every day?",
                "What things do you like to get done every week?",
                "What are things you like to do occasionally?",
                "What things do you find challenging to do?",
            ],
        )
        self.assertIs(question("weekly"), WEEKLY)
        with self.assertRaises(ValueError):
            question("monthly")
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
        for bad in ("c housework DEX Too early", "[monthly]\nc housework DEX Nope",
                    "[weekly]\nc housework DEX"):  # fmt: skip
            with self.assertRaises(ValueError, msg=bad):
                parse_catalogue(bad)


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
            self.routine.answer("monthly", [Answer("Fine")])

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
