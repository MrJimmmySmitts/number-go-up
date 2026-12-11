"""Tests for the Quest Forge: a goal and five answers made into a quest's plan."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.domain.errors import UserError
from numbergoup.domain.quest_file import read_quest_text, write_quest
from numbergoup.domain.quest_forge import (
    LEAST_STAGES,
    TEMPLATES,
    Answers,
    Kind,
    Pace,
    Start,
    forge,
)
from numbergoup.service.book import Book
from numbergoup.storage.database import Database
from numbergoup.wording.quest_board import plan_outline

TODAY = date(2026, 12, 10)


class ForgeRulesTests(unittest.TestCase):
    def test_every_kind_makes_a_plan_that_imports(self) -> None:
        for kind in Kind:
            plan = forge(Answers("  Open a   bakery stall ", kind), TODAY)
            self.assertEqual(plan.title, "Open a bakery stall")
            self.assertEqual(len(plan.stages), len(TEMPLATES[kind]), kind)
            self.assertEqual(read_quest_text(write_quest(plan)), plan, kind)
            for stage in plan.stages:
                self.assertTrue(stage.steps[-1].gate, "each stage ends in a checkpoint")
                self.assertFalse(any(step.gate for step in stage.steps[:-1]))

    def test_without_a_day_the_stages_are_paced_by_the_hours(self) -> None:
        light = forge(Answers("Goal", Kind.LEARN, pace=Pace.LIGHT), TODAY)
        full = forge(Answers("Goal", Kind.LEARN, pace=Pace.FULL), TODAY)
        self.assertEqual(light.stages[0].setting.due, TODAY + timedelta(weeks=4))
        self.assertEqual(full.stages[0].setting.due, TODAY + timedelta(weeks=1))
        days = [stage.setting.due for stage in light.stages]
        self.assertEqual(days, sorted(days))

    def test_with_a_day_the_stages_spread_evenly_to_it(self) -> None:
        by = TODAY + timedelta(days=120)
        plan = forge(Answers("Goal", Kind.LAUNCH, by=by), TODAY)
        self.assertEqual(plan.stages[-1].setting.due, by)
        self.assertEqual(plan.stages[0].setting.due, TODAY + timedelta(days=30))

    def test_how_far_along_drops_the_stages_behind_but_keeps_some(self) -> None:
        fresh = forge(Answers("Goal", Kind.MONEY), TODAY)
        along = forge(Answers("Goal", Kind.MONEY, start=Start.UNDER_WAY), TODAY)
        self.assertEqual(along.stages[0].name, fresh.stages[2].name)
        self.assertGreaterEqual(len(along.stages), LEAST_STAGES)

    def test_bad_answers_are_refused(self) -> None:
        for answers in (
            Answers("   ", Kind.LAUNCH),
            Answers("x" * 81, Kind.LAUNCH),
            Answers("Goal", Kind.LAUNCH, by=TODAY),
            Answers("Goal", Kind.LAUNCH, by=TODAY - timedelta(days=1)),
            Answers("Goal", Kind.LAUNCH, by=TODAY + timedelta(days=6 * 365)),
        ):
            with self.assertRaises(UserError, msg=answers):
                forge(answers, TODAY)

    def test_the_outline_lists_stages_days_and_checkpoints(self) -> None:
        plan = forge(Answers("Goal", Kind.CREATE, pace=Pace.FULL), TODAY)
        outline = plan_outline(plan).splitlines()
        self.assertEqual(outline[0], "Goal")
        self.assertIn("Plan it · by 17 Dec 2026", outline)
        self.assertIn("  ⚑ Plan it: look back, then go on", outline)


class ForgeServiceTests(unittest.TestCase):
    def test_forging_adds_the_quest_with_its_days(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            database = Database(Path(folder) / "book.db")
            try:
                board = Book(database, clock=lambda: TODAY).quest_board
                answers = Answers("Run a half marathon", Kind.FITNESS, pace=Pace.STEADY)
                self.assertEqual(board.preview(answers), forge(answers, TODAY))
                state = board.forge(answers)
                self.assertEqual(state.quest.title, "Run a half marathon")
                self.assertEqual(state.stages[0].due, TODAY + timedelta(weeks=2))
                self.assertTrue(state.stages[1].sealed, "behind the first checkpoint")
            finally:
                database.close()


if __name__ == "__main__":
    unittest.main()
