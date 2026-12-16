"""Tests for the streak tiers, the one-off rewards and the lock on paying twice."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from checks import import_quest, in_the_daytime

from numbergoup.domain.constants import DATABASE_NAME
from numbergoup.domain.quest_board import STEP_XP
from numbergoup.domain.quest_claims import Claim, owners, step_key
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.rewards import (
    GAME,
    MAX_AMOUNT,
    RECORD_COIN,
    RECORD_XP,
    REWARD,
    SECRET_COIN,
    SECRET_XP,
    Reward,
    record_reward,
    secret_reward,
    unique,
)
from numbergoup.domain.skills import Skill
from numbergoup.domain.streaks import next_tier, streak_bonus
from numbergoup.service.book import Book
from numbergoup.storage.database import Database
from numbergoup.storage.ledger import LedgerStore

DAY = date(2026, 12, 20)
QUEST = "# Tidy the shed\n\n## Clear out\n- [ ] Empty the shelves\n- [ ] Sweep the floor\n"


class StreakTierTests(unittest.TestCase):
    def test_the_tiers_rise_with_no_cap(self) -> None:
        days = [1, 2, 3, 6, 7, 14, 29, 30, 60, 99, 100, 364, 365, 1000]
        bonuses = [0, 0, 10, 10, 20, 30, 30, 50, 75, 75, 100, 100, 150, 150]
        self.assertEqual([streak_bonus(n) for n in days], bonuses)

    def test_the_next_tier(self) -> None:
        self.assertEqual(next_tier(0), (3, 10))
        self.assertEqual(next_tier(7), (14, 30))
        self.assertIsNone(next_tier(365), "the top tier")


class RewardTests(unittest.TestCase):
    def test_a_record_pays_once_a_day_and_a_longest_streak_at_its_tiers(self) -> None:
        best = record_reward("Most XP in a day", 300, DAY, streak=False)
        key = "record|Most XP in a day|2026-12-20"
        self.assertEqual(best, Reward(key, RECORD_XP, RECORD_COIN))
        self.assertIsNone(record_reward("Longest streak", 8, DAY, streak=True), "between tiers")
        at_tier = record_reward("Longest streak", 14, DAY, streak=True)
        self.assertEqual(at_tier, Reward("record|Longest streak|14", RECORD_XP, RECORD_COIN))
        self.assertEqual(secret_reward("banana"), Reward("secret|banana", SECRET_XP, SECRET_COIN))

    def test_each_key_pays_once(self) -> None:
        first, again = Reward("k", 5, 1), Reward("k", 50, 10)
        self.assertEqual(unique([first, again, Reward("j", 1, 1)]), [first, Reward("j", 1, 1)])

    def test_damaged_or_hostile_entries_are_ignored(self) -> None:
        self.assertEqual(Reward.from_data(Reward("k", 5, 1).data()), Reward("k", 5, 1))
        hostile: list[dict[str, object]] = [
            {},
            {"key": "k", "xp": "5", "coin": 1},
            {"key": "k", "xp": True, "coin": 1},
            {"key": "k", "xp": -5, "coin": 1},
            {"key": "k", "xp": MAX_AMOUNT + 1, "coin": 1},
            {"key": "k" * 1000, "xp": 1, "coin": 1},
            {"key": "'; DROP TABLE ledger; --", "xp": 1.5, "coin": 1},
            {"key": "", "xp": 1, "coin": 1},
        ]
        for data in hostile:
            with self.subTest(data=data):
                self.assertIsNone(Reward.from_data(data))


class ClaimTests(unittest.TestCase):
    def test_a_step_is_named_by_its_quest_milestone_and_title(self) -> None:
        self.assertEqual(
            step_key(" Tidy  the Shed", "Clear out", "Sweep the FLOOR "),
            step_key("tidy the shed", "clear  out", "sweep the floor"),
        )
        self.assertNotEqual(step_key("a", "b", "c"), step_key("a", "", "c"))

    def test_the_first_claim_wins(self) -> None:
        found = owners([Claim("k", "first"), Claim("k", "second"), Claim("j", "second")])
        self.assertEqual(found, {"k": "first", "j": "second"})

    def test_damaged_claims_are_ignored(self) -> None:
        self.assertEqual(Claim.from_data({"key": "k", "quest": "q"}), Claim("k", "q"))
        for data in ({}, {"key": 1, "quest": "q"}, {"key": "k", "quest": "q" * 500}):
            with self.subTest(data=data):
                self.assertIsNone(Claim.from_data(data))


class BookTestCase(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.today = DAY
        self.database = Database(Path(folder.name) / DATABASE_NAME)
        in_the_daytime(self)
        self.book = Book(self.database, clock=lambda: self.today)
        self.addCleanup(lambda: self.book.close())
        self.ledger = LedgerStore(self.database)


class PaidRewardTests(BookTestCase):
    def test_a_secret_pays_once(self) -> None:
        for _ in range(10):
            self.book.journal.add(DAY, "banana")
        coin, xp = self.book.coin.balance(), self.book.progress.character().total
        found = self.book.secrets.discover()
        assert found is not None
        self.assertEqual((found.xp, found.coin), (SECRET_XP, SECRET_COIN))
        self.assertEqual(self.book.coin.balance() - coin, SECRET_COIN)
        self.assertEqual(self.book.progress.character().total - xp, SECRET_XP)
        self.assertEqual(self.book.progress.rewards.pay([secret_reward("banana")]), (0, 0))

    def test_a_reward_synced_twice_and_a_hostile_one_count_once(self) -> None:
        at = datetime(2026, 12, 20, 9, tzinfo=UTC)
        for data in (
            Reward("secret|banana", 100, 25).data(),
            Reward("secret|banana", 100, 25).data(),  # found on two devices before a sync
            {"key": "secret|evil", "xp": 10**9, "coin": 10**9},
        ):
            self.ledger.add(GAME, REWARD, at, data)
        self.assertEqual(self.book.progress.rewards.totals(), (100, 25))
        self.assertEqual(self.book.coin.balance(), 25)

    def test_a_record_pays_its_reward_once_a_day(self) -> None:
        task = self.book.tasks.add("Water the plants", Rarity.COMMON, [Skill.STRENGTH])
        other = self.book.tasks.add("Feed the cat", Rarity.COMMON, [Skill.STRENGTH])
        self.today = DAY - timedelta(days=1)
        self.book.tasks.log(task.id)
        self.today = DAY
        self.book.tasks.log(task.id)
        outcome = self.book.tasks.log(other.id)
        self.assertIn("Most tasks in a day: 2", outcome.new_records)
        paid = self.book.progress.rewards.totals()
        self.assertGreaterEqual(paid[0], RECORD_XP)
        self.book.tasks.undo_log(other.id)
        again = self.book.tasks.log(other.id)
        self.assertIn("Most tasks in a day: 2", again.new_records, "said again after an undo")
        self.assertEqual(self.book.progress.rewards.totals(), paid, "but not paid again")


class LockTests(BookTestCase):
    def test_a_task_made_again_pays_nothing_the_same_day(self) -> None:
        task = self.book.tasks.add("Water the plants", Rarity.EPIC, [Skill.STRENGTH])
        self.assertGreater(self.book.tasks.log(task.id).xp, 0)
        coin, xp = self.book.coin.balance(), self.book.progress.character().total
        self.book.tasks.delete(task.id)
        again = self.book.tasks.add("water the plants", Rarity.EPIC, [Skill.STRENGTH])
        outcome = self.book.tasks.log(again.id)
        self.assertEqual((outcome.xp, outcome.coin), (0, 0))
        self.assertEqual(self.book.coin.balance(), coin)
        self.assertEqual(self.book.progress.character().total, xp)
        self.today += timedelta(days=1)
        self.assertGreater(self.book.tasks.log(again.id).xp, 0, "it pays again tomorrow")

    def test_a_quest_added_again_pays_nothing_for_steps_already_paid(self) -> None:
        first = import_quest(self.book.quest_board, QUEST)
        ids = [step.id for step in first.steps]
        self.book.quest_board.tick(ids[0])
        boxes = sum(self.book.prizes.collection().boxes.values())
        finished = self.book.quest_board.tick(ids[1])
        self.assertTrue(finished.prize_box)
        self.book.quest_board.delete(first.quest.id)
        copy = import_quest(self.book.quest_board, QUEST)
        outcomes = [self.book.quest_board.tick(step.id) for step in copy.steps]
        self.assertEqual([outcome.xp for outcome in outcomes], [0, 0])
        self.assertEqual(outcomes[-1].prize_box, "", "no second prize box")
        self.assertEqual(sum(self.book.prizes.collection().boxes.values()), boxes + 1)
        self.assertEqual(self.book.quest_board.quest(copy.quest.id).xp, 0)

    def test_two_copies_at_once_pay_once(self) -> None:
        one, two = (import_quest(self.book.quest_board, QUEST) for _ in range(2))
        self.assertEqual(self.book.quest_board.tick(one.steps[0].id).xp, STEP_XP)
        self.assertEqual(self.book.quest_board.tick(two.steps[0].id).xp, 0)
        self.book.quest_board.untick(one.steps[0].id)
        self.assertEqual(self.book.quest_board.tick(one.steps[0].id).xp, STEP_XP, "its own")

    def test_a_copy_done_before_claims_keeps_paying(self) -> None:
        done = QUEST.replace("- [ ] Empty", "- [x] Empty")
        old = import_quest(self.book.quest_board, done)
        with self.database.transaction() as connection:  # as before claims were kept
            connection.execute("DELETE FROM ledger")
        before = self.book.quest_board.quest(old.quest.id).xp
        self.assertEqual(before, STEP_XP)
        copy = import_quest(self.book.quest_board, QUEST)
        self.assertEqual(self.book.quest_board.tick(copy.steps[0].id).xp, 0)
        self.assertEqual(self.book.quest_board.quest(old.quest.id).xp, before, "still paid")


if __name__ == "__main__":
    unittest.main()
