"""Item cards: what each tooltip says, laid out like an RPG item's description."""

from __future__ import annotations

import unittest

from numbergoup.design import AA_TEXT, contrast, roles
from numbergoup.domain.categories import Category
from numbergoup.domain.progress import Progress
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.schedule import EVERY_DAY
from numbergoup.domain.skills import Skill
from numbergoup.domain.tasks import Task, TaskState
from numbergoup.games.coin import coin_for
from numbergoup.palette import Background, Highlight, rarity_colour, stat_colour, theme
from numbergoup.wording.item_cards import (
    CATEGORY_FLAVOUR,
    STAT_FLAVOUR,
    level_card,
    stat_card,
    streak_card,
    task_card,
)

MONDAY_AND_THURSDAY = 0b0001001


def state_of(
    *,
    rarity: Rarity = Rarity.RARE,
    skills: tuple[Skill, ...] = (Skill.STRENGTH,),
    weekdays: int = EVERY_DAY,
    done: bool = False,
    streak: int = 0,
    best: int = 0,
    bonus: int = 0,
) -> TaskState:
    """Return a task as it stands today."""
    task = Task(1, "Go for a run", rarity, skills, category=Category.FITNESS, weekdays=weekdays)
    return TaskState(task, done, streak, best, times_logged=3, bonus_percent=bonus)


class TaskCardTests(unittest.TestCase):
    def test_a_daily_task_says_its_rarity_reward_and_how_to_finish_it(self) -> None:
        card = task_card(state_of())
        self.assertEqual(card.title, "Go for a run")
        self.assertIs(card.tone, Rarity.RARE, "the title is in the rarity's colour")
        self.assertEqual(card.kind, "Rare daily task")
        self.assertIn("Trains Strength", card.details)
        self.assertEqual(
            card.effects,
            (f"+{state_of().reward} XP", f"+{coin_for(Rarity.RARE)} coin"),
        )
        self.assertIn("Hold until the ring fills", card.hint)
        self.assertEqual(card.flavour, CATEGORY_FLAVOUR[Category.FITNESS])

    def test_a_duty_says_its_days_and_a_shared_task_says_so(self) -> None:
        card = task_card(
            state_of(weekdays=MONDAY_AND_THURSDAY, skills=(Skill.STRENGTH, Skill.INTELLIGENCE))
        )
        self.assertEqual(card.kind, "Rare weekly duty")
        self.assertIn("Due Mon & Thu", card.details)
        self.assertIn("Trains Strength and Intelligence (its XP is shared)", card.details)

    def test_a_streak_and_its_bonus_show(self) -> None:
        card = task_card(state_of(streak=4, best=9, bonus=10))
        self.assertIn("Streak 4 · best 9", card.details)
        self.assertIn("(10% streak bonus)", card.effects[0])
        self.assertFalse(any("Streak" in line for line in task_card(state_of()).details))

    def test_a_done_task_says_what_it_earned_and_how_to_undo(self) -> None:
        card = task_card(state_of(done=True))
        self.assertTrue(all(effect.endswith(" earned") for effect in card.effects))
        self.assertIn("Right-click to undo", card.hint)


class CharacterCardTests(unittest.TestCase):
    def test_the_level_card_gives_the_next_rank_and_what_is_left(self) -> None:
        card = level_card(Progress(level=1, into=40, needed=240, total=40))
        self.assertEqual(card.title, "Level 1 · Novice")
        self.assertIn("Next rank: Apprentice, at level 3", card.details)
        self.assertEqual(card.effects, ("200 XP to level 2",))

    def test_a_stat_card_is_in_its_stats_colour_with_its_own_flavour(self) -> None:
        card = stat_card(Skill.INTELLIGENCE, Progress(level=2, into=10, needed=100, total=110))
        self.assertIs(card.tone, Skill.INTELLIGENCE)
        self.assertIn("Trained by work, study, reading, admin and money", card.details)
        self.assertEqual(card.effects, ("90 XP to level 3",))
        self.assertEqual(card.flavour, STAT_FLAVOUR[Skill.INTELLIGENCE])

    def test_no_streak_says_how_to_start_one(self) -> None:
        self.assertEqual(streak_card(0, 5).title, "No streak yet")
        self.assertIn("Finish a task", streak_card(0, 5).hint)
        self.assertEqual(streak_card(3, 5).hint, "")

    def test_every_stat_and_category_has_flavour(self) -> None:
        self.assertEqual(set(STAT_FLAVOUR), set(Skill))
        self.assertEqual(set(CATEGORY_FLAVOUR), set(Category))


class CardColourTests(unittest.TestCase):
    def test_every_colour_on_a_card_reads_on_the_tooltip_in_every_theme(self) -> None:
        for background in Background:
            for highlight in Highlight:
                palette = theme(background, highlight)
                colours = {
                    "title": roles(palette).accent_text,
                    "kind": palette.muted,
                    "text": palette.text,
                    "effect": palette.green,
                    "flavour": palette.amber,
                    **{rarity.value: rarity_colour(rarity, palette) for rarity in Rarity},
                    **{skill.value: stat_colour(skill, palette) for skill in Skill},
                }
                for name, colour in colours.items():
                    with self.subTest(theme=f"{background.value}/{highlight.value}", part=name):
                        self.assertGreaterEqual(contrast(colour, palette.raised), AA_TEXT)


if __name__ == "__main__":
    unittest.main()
