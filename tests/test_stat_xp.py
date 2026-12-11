"""The stats earning XP: sharing it between them, their levels, choosing them, starting fresh."""

from __future__ import annotations

import tempfile
import unittest
from datetime import date
from pathlib import Path

from checks import add_default_tasks
from sketchkit.fit import Fit
from sketchkit.flet.canvas import CanvasSketch

from numbergoup.domain.constants import DATABASE_NAME
from numbergoup.domain.errors import UserError
from numbergoup.domain.progress import progress_for
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import DEFAULT_SKILL, Skill, split_xp
from numbergoup.emblems import draw_emblem, draw_emblems
from numbergoup.palette import DEFAULT_THEME, THEMES, stat_colour
from numbergoup.service.book import Book
from numbergoup.service.routine import Answer
from numbergoup.storage.database import Database

TODAY = date(2026, 12, 10)


class SplitTests(unittest.TestCase):
    """Sharing a completion's XP between its task's stats."""

    def test_one_stat_takes_it_all(self) -> None:
        self.assertEqual(split_xp(25, [Skill.INTELLIGENCE]), {Skill.INTELLIGENCE: 25})

    def test_shared_evenly_and_always_adds_up(self) -> None:
        shares = split_xp(25, [Skill.CONSTITUTION, Skill.DEXTERITY])
        self.assertEqual(sum(shares.values()), 25)
        self.assertEqual(sorted(shares.values()), [12, 13])
        for xp in range(60):
            for count in range(1, 7):
                skills = list(Skill)[:count]
                self.assertEqual(sum(split_xp(xp, skills).values()), xp, (xp, count))

    def test_repeats_and_order_dont_matter(self) -> None:
        self.assertEqual(
            split_xp(10, [Skill.CHARISMA, Skill.STRENGTH, Skill.CHARISMA]),
            split_xp(10, [Skill.STRENGTH, Skill.CHARISMA]),
        )

    def test_no_stats_falls_back_to_the_default(self) -> None:
        self.assertEqual(split_xp(10, []), {DEFAULT_SKILL: 10})


class StatServiceTests(unittest.TestCase):
    """Logging tasks trains their stats; choosing stats; clearing every task."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.book = Book(Database(Path(self._dir.name) / DATABASE_NAME), clock=lambda: TODAY)
        add_default_tasks(self.book)

    def tearDown(self) -> None:
        self.book.close()
        self._dir.cleanup()

    def test_a_completion_trains_each_of_its_stats(self) -> None:
        task = self.book.tasks.add(
            "Cook a big stew", Rarity.UNCOMMON, [Skill.DEXTERITY, Skill.CONSTITUTION]
        )
        before = self.book.progress.stats()
        self.book.tasks.log(task.id)
        after = self.book.progress.stats()
        gained = {skill: after[skill].total - before[skill].total for skill in Skill}
        self.assertEqual(gained[Skill.DEXTERITY] + gained[Skill.CONSTITUTION], Rarity.UNCOMMON.xp)
        self.assertGreater(gained[Skill.DEXTERITY], 0)
        self.assertGreater(gained[Skill.CONSTITUTION], 0)
        self.assertEqual(gained[Skill.STRENGTH], 0)

    def test_stat_levels_come_from_their_xp(self) -> None:
        task = self.book.tasks.add("Lift heavy things", Rarity.LEGENDARY, [Skill.STRENGTH])
        self.book.tasks.log(task.id)
        stats = self.book.progress.stats()
        self.assertEqual(set(stats), set(Skill))
        self.assertEqual(stats[Skill.STRENGTH], progress_for(Rarity.LEGENDARY.xp))
        self.assertEqual(stats[Skill.WISDOM].level, 1)

    def test_choosing_stats(self) -> None:
        task = self.book.tasks.add("Write a poem", Rarity.COMMON, [Skill.INTELLIGENCE])
        self.book.tasks.set_skills(task.id, [Skill.WISDOM, Skill.INTELLIGENCE, Skill.WISDOM])
        state = next(s for s in self.book.tasks.states() if s.task.id == task.id)
        self.assertEqual(state.task.skills, (Skill.INTELLIGENCE, Skill.WISDOM))
        with self.assertRaises(UserError):
            self.book.tasks.set_skills(task.id, [])

    def test_changing_stats_leaves_past_xp_where_it_was(self) -> None:
        task = self.book.tasks.add("Write a poem", Rarity.COMMON, [Skill.INTELLIGENCE])
        self.book.tasks.log(task.id)
        self.book.tasks.set_skills(task.id, [Skill.WISDOM])
        stats = self.book.progress.stats()
        self.assertEqual(stats[Skill.INTELLIGENCE].total, Rarity.COMMON.xp)
        self.assertEqual(stats[Skill.WISDOM].total, 0)

    def test_starting_fresh_clears_every_task_but_keeps_what_they_earned(self) -> None:
        state = self.book.tasks.states()[0]
        self.book.tasks.log(state.task.id)
        self.book.journal.add(TODAY, "A bullet before starting fresh")
        level_before = self.book.progress.character()
        stats_before = self.book.progress.stats()
        records_before = self.book.progress.records()
        count = len(self.book.tasks.states())
        self.assertGreater(count, 0)

        self.assertEqual(self.book.tasks.clear_all(), count)

        self.assertEqual(self.book.tasks.states(), [])
        self.assertEqual(self.book.tasks.daily(), [])
        self.assertEqual(self.book.progress.character(), level_before)
        self.assertEqual(self.book.progress.stats(), stats_before)
        self.assertEqual(self.book.progress.records().total_logged, records_before.total_logged)
        self.assertEqual(len(self.book.journal.entries_on(TODAY)), 1, "the journal stays")
        self.assertEqual(self.book.tasks.clear_all(), 0, "nothing left to clear")

    def test_the_survey_makes_a_new_set_after_starting_fresh(self) -> None:
        self.book.tasks.clear_all()
        ideas = self.book.routine.ideas("every_day")
        self.assertTrue(ideas)
        self.assertFalse(any(idea.taken for idea in ideas), "cleared tasks are offered again")
        picked = [Answer(idea.title) for idea in ideas[:3]]
        self.book.routine.answer("every_day", picked)
        titles = {state.task.title for state in self.book.tasks.states()}
        self.assertEqual(titles, {answer.title for answer in picked})


class EmblemTests(unittest.TestCase):
    """Each stat's emblem draws inside its square, in its colour."""

    def test_each_emblem_draws_inside_its_square(self) -> None:
        for skill in Skill:
            sketch = CanvasSketch(Fit(1.0, 0.0, 0.0), DEFAULT_THEME)
            draw_emblem(sketch, skill, x=10, y=20, size=40, colour="#123456")
            self.assertTrue(sketch.marks, skill)
            sketch_big = CanvasSketch(Fit(1.0, 0.0, 0.0), DEFAULT_THEME)
            draw_emblem(sketch_big, skill, x=10, y=20, size=80, colour="#123456")
            self.assertEqual(len(sketch.marks), len(sketch_big.marks), "the same at any size")

    def test_several_emblems_share_the_space(self) -> None:
        sketch = CanvasSketch(Fit(1.0, 0.0, 0.0), DEFAULT_THEME)
        draw_emblems(sketch, (), width=100, height=40, colours=lambda _skill: "#000000")
        self.assertEqual(sketch.marks, [])
        draw_emblems(sketch, (Skill.STRENGTH,), width=0, height=40, colours=lambda _s: "#000000")
        self.assertEqual(sketch.marks, [])
        draw_emblems(
            sketch,
            (Skill.STRENGTH, Skill.INTELLIGENCE),
            width=100,
            height=40,
            colours=lambda _s: "#000000",
        )
        self.assertTrue(sketch.marks)

    def test_every_stat_has_its_own_colour_in_each_theme(self) -> None:
        for palette in THEMES.values():
            colours = {stat_colour(skill, palette) for skill in Skill}
            self.assertEqual(len(colours), len(Skill))


if __name__ == "__main__":
    unittest.main()
