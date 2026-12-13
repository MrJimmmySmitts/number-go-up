"""Tests for moments: how each thing done is shown, what's said, and the coins that burst."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.domain.progress import Outcome
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.tasks import Task
from numbergoup.wording.moments import Coins, Showing, moment_of


def outcome(**changes: object) -> Outcome:
    fields: dict[str, object] = {
        "xp": 15,
        "coin": 0,
        "bonus_percent": 0,
        "character_level_up": None,
        "new_records": [],
    }
    fields.update(changes)
    return Outcome(**fields)  # type: ignore[arg-type]


class MomentTests(unittest.TestCase):
    def test_a_quest_step_is_inline_with_a_few_coins(self) -> None:
        moment = moment_of(outcome())
        self.assertIs(moment.showing, Showing.INLINE)
        self.assertEqual((moment.headings, moment.lines), ((), ()))
        self.assertEqual(moment.coins, Coins.FEW, "a step is worth a few coins bursting out")

    def test_nothing_earned_bursts_nothing(self) -> None:
        self.assertEqual(moment_of(outcome(xp=0)).coins, Coins.NONE)

    def test_a_milestone_is_a_brief_pop_up_with_its_name(self) -> None:
        moment = moment_of(outcome(quest_milestone="stage", milestone_name="M1 Groundwork"))
        self.assertIs(moment.showing, Showing.BRIEF)
        self.assertEqual(moment.headings, ("MILESTONE REACHED",))
        self.assertEqual(moment.lines, ("M1 Groundwork",))
        self.assertEqual(moment.coins, Coins.MANY)

    def test_a_finished_quest_lasts_until_dismissed_and_showers_coins(self) -> None:
        moment = moment_of(
            outcome(quest_milestone="quest", milestone_name="Run a 5K", prize_box="The Forge")
        )
        self.assertIs(moment.showing, Showing.LASTING)
        self.assertEqual(moment.headings, ("QUEST COMPLETE",))
        self.assertIn("Run a 5K: a trophy for the hall", moment.lines)
        self.assertIn("A prize box for The Forge waits in Side Quests", moment.lines)
        self.assertEqual(moment.coins, Coins.SHOWER)

    def test_all_the_dailies_done_showers_coins_in_a_brief_pop_up(self) -> None:
        moment = moment_of(outcome(board_cleared=True, coin=2))
        self.assertIs(moment.showing, Showing.BRIEF)
        self.assertIn("BOARD CLEARED", moment.headings)
        self.assertEqual(moment.coins, Coins.SHOWER)

    def test_a_record_and_a_level_up_are_brief_pop_ups(self) -> None:
        record = moment_of(outcome(new_records=["Most tasks in a day: 9"]))
        self.assertIs(record.showing, Showing.BRIEF)
        self.assertEqual(record.headings, ("NEW RECORD",))
        self.assertEqual(record.lines, ("Most tasks in a day: 9",))
        level = moment_of(outcome(character_level_up=3))
        self.assertIs(level.showing, Showing.BRIEF)
        self.assertEqual(level.headings[0], "LEVEL UP")
        self.assertTrue(level.lines[0].startswith("You are now level 3"))
        self.assertEqual(level.coins, Coins.MANY)

    def test_the_biggest_wins_and_every_heading_is_kept(self) -> None:
        moment = moment_of(
            outcome(quest_milestone="quest", milestone_name="Q", new_records=["A record"])
        )
        self.assertIs(moment.showing, Showing.LASTING)
        self.assertEqual(moment.headings, ("NEW RECORD", "QUEST COMPLETE"))

    def test_rare_loot_names_its_rarity_and_task(self) -> None:
        task = Task(id=1, title="Deep clean the oven", rarity=Rarity.LEGENDARY, skills=())
        moment = moment_of(outcome(rarity=Rarity.LEGENDARY, task=task, coin=5))
        self.assertIs(moment.showing, Showing.BRIEF)
        self.assertEqual(moment.headings[0], "LEGENDARY")
        self.assertEqual(moment.lines[0], "Deep clean the oven")
        rare = moment_of(outcome(rarity=Rarity.RARE, task=task, coin=2))
        self.assertIs(rare.showing, Showing.INLINE)

    def test_a_critical_says_double_coin(self) -> None:
        moment = moment_of(outcome(critical=True, coin=4))
        self.assertIs(moment.showing, Showing.BRIEF)
        self.assertIn("CRITICAL", moment.headings)
        self.assertTrue(any(line.startswith("Double coin") for line in moment.lines))
        self.assertEqual(moment.coins, Coins.MANY)

    def test_the_heading_joins_them(self) -> None:
        moment = moment_of(outcome(board_cleared=True, critical=True, coin=2))
        self.assertEqual(moment.heading, "BOARD CLEARED  ·  CRITICAL")


if __name__ == "__main__":
    unittest.main()
