"""Values existing profiles depend on, pinned by value.

The mutation run of 18 Dec 2026 changed each of these and no test noticed. Each one is
stored in a profile (a category, a setting's name, a ledger entry's game and action, a
game's, secret's or prize's key) or worked out again from what a profile holds (which
finished tasks were criticals, the coin a streak adds, the shards a duplicate prize turns
into), so changing it would quietly change people's profiles. The expected values are
written out here, never worked out by the code under test.
"""

from __future__ import annotations

import os
import sys
import unittest
from datetime import date
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.domain import rewards, secrets, settings
from numbergoup.domain.categories import Category
from numbergoup.games import taproom
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.coin import is_critical, with_streak
from numbergoup.games.prizes.catalogue import CATALOGUE, SHARDS, Slot


class CriticalTests(unittest.TestCase):
    """Which tasks were criticals: coin is worked out again from them on every open."""

    def test_the_criticals_of_a_day_are_these_titles(self) -> None:
        titles = [f"Task number {n}" for n in range(200)]
        found = [title for title in titles if is_critical(title, date(2026, 12, 3))]
        self.assertEqual(
            found,
            [
                "Task number 13",
                "Task number 15",
                "Task number 29",
                "Task number 62",
                "Task number 80",
                "Task number 122",
                "Task number 144",
                "Task number 178",
                "Task number 183",
                "Task number 194",
            ],
        )

    def test_the_same_title_on_another_day_rolls_again(self) -> None:
        self.assertTrue(is_critical("Task number 13", date(2026, 12, 3)))
        self.assertFalse(is_critical("Task number 13", date(2026, 12, 4)))
        self.assertFalse(
            any(is_critical("Walk the dog", date(2026, 12, day)) for day in range(1, 32))
        )


class StreakCoinTests(unittest.TestCase):
    """The coin a streak's bonus adds to a task's."""

    def test_the_bonus_is_a_percentage_rounded_up(self) -> None:
        self.assertEqual(with_streak(101, 100), 202)
        self.assertEqual(with_streak(7, 10), 8)
        self.assertEqual(with_streak(250, 30), 325)
        self.assertEqual(with_streak(10, 0), 10)


class StoredNameTests(unittest.TestCase):
    """Names written into a profile's rows, which older profiles already hold."""

    def test_categories_keep_their_stored_values(self) -> None:
        self.assertEqual(
            {category.name: category.value for category in Category},
            {
                "SELF_CARE": "self_care",
                "FITNESS": "fitness",
                "HOUSEWORK": "housework",
                "COOKING": "cooking",
                "GARDEN": "garden",
                "PETS": "pets",
                "WORK": "work",
                "BUSINESS": "business",
                "LEARNING": "learning",
                "CODING": "coding",
                "CREATIVE": "creative",
                "SOCIAL": "social",
                "MONEY": "money",
                "ADMIN": "admin",
                "MINDFULNESS": "mindfulness",
                "HOBBIES": "hobbies",
                "COMMUNITY": "community",
                "ADVENTURE": "adventure",
                "MAINTENANCE": "maintenance",
                "OTHER": "other",
            },
        )

    def test_settings_keep_their_stored_names(self) -> None:
        self.assertEqual(
            (
                settings.CHARACTER_NAME,
                settings.UNLINKED_DEVICES,
                settings.UNLINKED_NAMES,
                settings.CHALLENGE_REROLL,
                settings.SUGGESTION_REROLL,
                settings.ROUTINE_SURVEY,
                settings.TOUR_SHOWN,
                settings.LICENCE_KEY,
                settings.MAIN_QUEST,
                settings.COUNTING,
            ),
            (
                "character.name",
                "sync.unlinked",
                "sync.unlinked.names",
                "challenges.reroll",
                "suggestions.reroll",
                "routine.survey",
                "tour.shown",
                "licence.key",
                "quest.main",
                "usage.counting",
            ),
        )

    def test_ledger_entries_keep_their_game_and_action_names(self) -> None:
        self.assertEqual(
            (taproom.GAME, taproom.FOUND, taproom.COLLECT, taproom.UPGRADE),
            ("taproom", "found", "collect", "upgrade"),
        )
        self.assertEqual(taproom.UPGRADE_KEYS, {"barrels", "cellar", "taps", "lanterns"})
        self.assertEqual((rewards.GAME, rewards.REWARD), ("rewards", "reward"))

    def test_games_keep_their_keys(self) -> None:
        # Finished games, records and prize boxes are kept under the game's key.
        self.assertEqual(
            [cabinet.key for cabinet in Cabinet],
            ["snake", "mines", "bricks", "pinball", "shed", "store", "tower", "fortune"],
        )

    def test_secrets_keep_their_keys(self) -> None:
        self.assertEqual(
            [secret.key for secret in secrets.SECRETS],
            [
                "banana", "night_shift", "larks", "palindrome", "pangram", "shouting",
                "polyglot", "sesquipedalian", "hello_world", "emoji", "deep_thought",
                "click_happy", "keyboard_warrior", "marathon", "double_life", "lucky_sevens",
                "weekend", "leap", "new_year", "halloween", "novelist", "midnight_oil",
                "philosopher", "echo", "palindrome_day", "pi_day",
            ],
        )  # fmt: skip


class PrizeTests(unittest.TestCase):
    """What's owned and worn is kept by key; shards are counted again from the ledger."""

    def test_slots_keep_their_keys(self) -> None:
        self.assertEqual(
            [slot.key for slot in Slot],
            [
                "body", "head", "apple", "board", "trail", "crash",
                "ball", "paddle", "blocks", "backdrop", "shatter",
            ],
        )  # fmt: skip

    def test_cosmetics_keep_their_keys(self) -> None:
        self.assertEqual(
            [cosmetic.key for cosmetic in CATALOGUE],
            [
                "snake.moss", "snake.sand", "snake.rust", "snake.ocean", "snake.ember",
                "snake.gold", "snake.pebble", "snake.acorn", "snake.crown", "snake.pear",
                "snake.plum", "snake.starfruit", "snake.golden-apple", "snake.linen",
                "snake.slate", "snake.meadow", "snake.dust", "snake.sparks", "snake.starlight",
                "snake.thud", "snake.splat", "snake.fireworks",
                "bricks.pewter", "bricks.copper", "bricks.cobalt", "bricks.starfire",
                "bricks.oak", "bricks.iron", "bricks.bronze", "bricks.mithril", "bricks.brushed",
                "bricks.blued", "bricks.damascus", "bricks.gilded", "bricks.soot",
                "bricks.brickwork", "bricks.ember-glow", "bricks.smoke", "bricks.sparks",
                "bricks.comet", "bricks.chips", "bricks.cinders", "bricks.starburst",
            ],
        )  # fmt: skip

    def test_a_duplicate_turns_into_these_shards(self) -> None:
        self.assertEqual(
            {rarity.name: shards for rarity, shards in SHARDS.items()},
            {"COMMON": 1, "UNCOMMON": 2, "RARE": 5, "EPIC": 10, "LEGENDARY": 25},
        )


if __name__ == "__main__":
    unittest.main()
