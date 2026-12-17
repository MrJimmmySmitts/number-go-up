"""Tests for levels from XP, the character's titles, and when a record counts as broken.

The level curve and the titles are pinned by value: changing them changes the level shown
on every existing profile, so a change has to be deliberate, here too.
"""

from __future__ import annotations

import os
import unittest
from dataclasses import replace

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing

from numbergoup.domain.progress import (
    CHARACTER_XP_SCALE,
    Records,
    character_title,
    next_title,
    progress_for,
    xp_for_next,
)

NOTHING_YET = Records(
    current_streak=0,
    longest_streak=0,
    longest_streak_end=None,
    best_day_xp=0,
    best_day_xp_date=None,
    best_day_tasks=0,
    best_day_tasks_date=None,
    best_journal=0,
    best_journal_date=None,
    total_logged=0,
    by_rarity={},
    top_streaks=[],
)


class LevelCurveTests(unittest.TestCase):
    """The XP each level needs, and the level reached from a total."""

    def test_each_level_needs_what_it_always_has(self) -> None:
        needed = [xp_for_next(level) for level in range(1, 8)]
        self.assertEqual(needed, [60, 153, 264, 390, 527, 674, 830])
        self.assertEqual(xp_for_next(10), 1343)
        self.assertEqual(xp_for_next(25), 4628)

    def test_the_character_needs_four_times_as_much(self) -> None:
        self.assertEqual(CHARACTER_XP_SCALE, 4)
        self.assertEqual(xp_for_next(3, CHARACTER_XP_SCALE), 4 * xp_for_next(3))

    def test_the_level_goes_up_exactly_at_the_boundary(self) -> None:
        cases = {  # total XP: (level, into it, needed for the next)
            0: (1, 0, 60),
            59: (1, 59, 60),
            60: (2, 0, 153),
            212: (2, 152, 153),
            213: (3, 0, 264),
            477: (4, 0, 390),
            1000: (5, 133, 527),
            100000: (34, 2080, 7009),
        }
        for total, (level, into, needed) in cases.items():
            with self.subTest(total=total):
                progress = progress_for(total)
                self.assertEqual((progress.level, progress.into, progress.needed),
                                 (level, into, needed))  # fmt: skip
                self.assertEqual(progress.total, total)

    def test_a_scaled_level_scales_every_step(self) -> None:
        progress = progress_for(240, CHARACTER_XP_SCALE)
        self.assertEqual((progress.level, progress.into, progress.needed), (2, 0, 612))
        self.assertEqual(progress_for(239, CHARACTER_XP_SCALE).level, 1)

    def test_fraction_is_how_far_through_the_level(self) -> None:
        self.assertEqual(progress_for(30).fraction, 0.5)
        self.assertEqual(progress_for(0).fraction, 0.0)


class TitleTests(unittest.TestCase):
    """The character's rank at each level, and the next one to reach."""

    def test_each_rank_starts_at_its_level(self) -> None:
        ranks = {
            1: "Novice", 2: "Novice", 3: "Apprentice", 4: "Apprentice", 5: "Journeyman",
            7: "Journeyman", 8: "Adept", 12: "Expert", 16: "Master", 19: "Master",
            20: "Grandmaster", 24: "Grandmaster", 25: "Legend", 60: "Legend",
        }  # fmt: skip
        for level, title in ranks.items():
            with self.subTest(level=level):
                self.assertEqual(character_title(level), title)

    def test_the_next_rank_is_the_nearest_above(self) -> None:
        self.assertEqual(next_title(1), (3, "Apprentice"))
        self.assertEqual(next_title(3), (5, "Journeyman"))
        self.assertEqual(next_title(24), (25, "Legend"))
        self.assertIsNone(next_title(25), "Legend is the top")


class BrokenRecordTests(unittest.TestCase):
    """A record fires once, when today first passes an earlier best."""

    def test_the_first_day_ever_breaks_no_record(self) -> None:
        after = replace(NOTHING_YET, longest_streak=1, today_xp=50, today_tasks=2)
        self.assertEqual(NOTHING_YET.beaten_by(after), [], "nothing earlier to beat")

    def test_passing_an_earlier_best_fires_once(self) -> None:
        before = replace(NOTHING_YET, today_xp=90, today_tasks=3, prior_best_xp=100,
                         prior_best_tasks=3)  # fmt: skip
        after = replace(before, today_xp=110, today_tasks=4)
        names = [record.name for record in before.beaten_by(after)]
        self.assertEqual(names, ["Most XP in a day", "Most tasks in a day"])
        again = replace(after, today_xp=130, today_tasks=5)
        self.assertEqual(after.beaten_by(again), [], "already past it: fired before")

    def test_equalling_a_best_isnt_beating_it(self) -> None:
        before = replace(NOTHING_YET, longest_streak=5, today_xp=90, today_tasks=2,
                         prior_best_xp=100, prior_best_tasks=3)  # fmt: skip
        level = replace(before, longest_streak=5, today_xp=100, today_tasks=3)
        self.assertEqual(before.beaten_by(level), [])

    def test_from_level_with_the_best_to_past_it_fires(self) -> None:
        before = replace(NOTHING_YET, today_xp=100, today_tasks=3, prior_best_xp=100,
                         prior_best_tasks=3)  # fmt: skip
        after = replace(before, today_xp=101, today_tasks=4)
        self.assertEqual(len(before.beaten_by(after)), 2)

    def test_a_longer_streak_than_before_is_a_record(self) -> None:
        before = replace(NOTHING_YET, longest_streak=5)
        (record,) = before.beaten_by(replace(before, longest_streak=6))
        self.assertEqual((record.said, record.streak), ("Longest streak: 6 days", True))


if __name__ == "__main__":
    unittest.main()
