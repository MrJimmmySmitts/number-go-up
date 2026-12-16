"""Tests for the Records section's figures: streaks, the Quest Board's records, the games'."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing

from checks import import_quest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.domain.quest_board import Quest, QuestState, Step, group_steps
from numbergoup.domain.quest_records import RECENT_QUESTS, quest_records
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.schedule import weekday_bit
from numbergoup.domain.skills import Skill
from numbergoup.domain.streaks import week_of, week_streaks
from numbergoup.games.arcade.scores import Played, Scores
from numbergoup.games.cabinets import Cabinet
from numbergoup.pocket.records import record_sections
from numbergoup.service.book import Book
from numbergoup.shelf.records import game_records, game_section
from numbergoup.storage.database import Database
from numbergoup.wording import records as words

THURSDAY = date(2026, 12, 10)
AT = datetime(2026, 12, 1, 9, tzinfo=UTC)

QUEST = """\
# Launch the coffee cart
From a plan to the first weekend.

## Advice
- [ ] Book a mentor session
- [ ] Call the council

## Money
- [ ] Order the credit reports
"""


def step(step_id: int, stage: str, done: date | None = None) -> Step:
    return Step(step_id, stage, step_id, f"step {step_id}", "", done)


def quest(title: str, *steps: Step) -> QuestState:
    return QuestState(Quest(0, title, title, ""), group_steps(list(steps)))


class WeekStreakTests(unittest.TestCase):
    def test_weeks_start_on_monday(self) -> None:
        self.assertEqual(week_of(THURSDAY), date(2026, 12, 7))
        self.assertEqual(week_of(date(2026, 12, 7)), date(2026, 12, 7))

    def test_a_week_counts_once_and_the_live_run_waits_for_this_week(self) -> None:
        days = [THURSDAY - timedelta(weeks=n) for n in (1, 2, 3)] + [THURSDAY - timedelta(days=8)]
        self.assertEqual(week_streaks(days, THURSDAY), (3, 3), "this week isn't done yet")
        self.assertEqual(week_streaks([*days, THURSDAY], THURSDAY), (4, 4))
        self.assertEqual(week_streaks(days, THURSDAY + timedelta(weeks=1)), (0, 3), "broken")

    def test_the_longest_run_can_be_an_old_one(self) -> None:
        old = [THURSDAY - timedelta(weeks=n) for n in (5, 6, 7)]
        self.assertEqual(week_streaks([*old, THURSDAY], THURSDAY), (1, 3))
        self.assertEqual(week_streaks([], THURSDAY), (0, 0))


class QuestRecordsTests(unittest.TestCase):
    def test_nothing_yet(self) -> None:
        records = quest_records([], THURSDAY)
        self.assertEqual((records.finished, records.steps_done, records.best_day), (0, 0, 0))
        self.assertIsNone(records.best_day_date)

    def test_quests_milestones_steps_and_the_best_day(self) -> None:
        tuesday, wednesday = THURSDAY - timedelta(days=2), THURSDAY - timedelta(days=1)
        done = quest(
            "Cart", step(1, "A", tuesday), step(2, "A", wednesday), step(3, "", wednesday)
        )
        going = quest("Shop", step(4, "B", wednesday), step(5, "B"), step(6, "C", THURSDAY))
        records = quest_records([done, going], THURSDAY)
        self.assertEqual(records.finished, 1)
        self.assertEqual(records.milestones, 2, "A and C: B is half done, and no name is none")
        self.assertEqual((records.steps_done, records.steps_total), (5, 6))
        self.assertEqual((records.best_day, records.best_day_date), (3, wednesday))
        self.assertEqual((records.current_streak, records.longest_streak), (3, 3))
        self.assertEqual(records.recent, (("Cart", wednesday),))
        self.assertEqual(records.xp, done.xp + going.xp)

    def test_the_quest_streak_ends_yesterday_until_a_step_today(self) -> None:
        days = [THURSDAY - timedelta(days=n) for n in (1, 2, 5)]
        states = [quest("Q", *(step(i, "", day) for i, day in enumerate(days, 1)))]
        records = quest_records(states, THURSDAY)
        self.assertEqual((records.current_streak, records.longest_streak), (2, 2))
        self.assertEqual(records.longest_streak_end, THURSDAY - timedelta(days=1))
        self.assertEqual(quest_records(states, THURSDAY + timedelta(days=2)).current_streak, 0)

    def test_the_latest_quests_finished_are_listed_newest_first(self) -> None:
        states = [quest(f"Q{n}", step(n, "", THURSDAY - timedelta(days=n))) for n in range(1, 9)]
        recent = quest_records(states, THURSDAY).recent
        self.assertEqual(len(recent), RECENT_QUESTS)
        self.assertEqual([title for title, _day in recent][:2], ["Q1", "Q2"])


class GameRecordsTests(unittest.TestCase):
    def test_none_played_lists_none(self) -> None:
        self.assertEqual(game_records(Scores()), [])
        section = game_section(Scores())
        self.assertEqual((section.lines, section.empty), ((), words.NO_GAMES))

    def test_each_variant_s_best_in_the_order_the_game_offers_them(self) -> None:
        scores = Scores(
            (
                Played(Cabinet.MINES, "intermediate.zen", 0, 65.0, AT, won=True),
                Played(Cabinet.MINES, "intermediate.zen", 0, 50.0, AT, won=True),
                Played(Cabinet.MINES, "beginner", 0, 30.0, AT, won=True),
                Played(Cabinet.MINES, "expert", 0, 99.0, AT),  # lost: no record
                Played(Cabinet.SNAKE, "classic", 120, 3.0, AT),
                Played(Cabinet.SNAKE, "levels", 0, 3.0, AT),  # no points: no record
            )
        )
        snake, locks = game_records(scores)
        self.assertEqual(snake.name, "Expeditions", "in the Side Quests' order")
        self.assertEqual([(b.variant, b.value) for b in snake.bests], [("Classic", "120")])
        self.assertEqual(snake.tally, "2 played")
        self.assertEqual(
            [(b.variant, b.value, b.when) for b in locks.bests],
            [
                ("Padlock  ·  Hardcore", "0:30", "1 Dec 2026"),
                ("Chest  ·  Zen", "0:50", "1 Dec 2026"),
            ],
        )
        self.assertEqual(locks.tally, "4 played  ·  3 won", "wins count against the clock")

    def test_an_unknown_variant_is_named_by_its_key(self) -> None:
        scores = Scores((Played(Cabinet.BRICKS, "anvil", 40, 1.0, AT),))
        (forge,) = game_records(scores)
        self.assertEqual([b.variant for b in forge.bests], ["anvil"])

    def test_the_phone_lists_a_game_then_its_bests(self) -> None:
        scores = Scores((Played(Cabinet.STORE, "week", 900, 1.0, AT),))
        lines = game_section(scores).lines
        self.assertEqual(lines[0], ("🔮 Arcane Supplies", "1 played"))
        self.assertEqual(lines[1], ("Arcane Supplies  ·  Week", "900  ·  1 Dec 2026"))


class BookRecordsTests(unittest.TestCase):
    """The records worked out from a profile: the journal's and weekly duties' streaks."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.database = Database(Path(self._dir.name) / "book.db")
        self.addCleanup(self.database.close)
        self.day = THURSDAY
        self.book = Book(self.database, clock=lambda: self.day)

    def test_journal_streak(self) -> None:
        for back in (3, 2, 1):
            self.book.journal.add(THURSDAY - timedelta(days=back), "a bullet")
        records = self.book.progress.records()
        self.assertEqual((records.journal_streak, records.journal_longest), (3, 3))
        self.assertEqual(records.journal_longest_end, THURSDAY - timedelta(days=1))

    def test_weekly_duties_count_weeks_and_dailies_count_days(self) -> None:
        duty = self.book.tasks.add(
            "Mow the lawn", Rarity.COMMON, (Skill.STRENGTH,), weekdays=weekday_bit(THURSDAY)
        )
        daily = self.book.tasks.add("Stretch", Rarity.COMMON, (Skill.STRENGTH,))
        for weeks in (2, 1, 0):
            self.day = THURSDAY - timedelta(weeks=weeks)
            self.book.tasks.log(duty.id)
            self.book.tasks.log(daily.id)
        records = self.book.progress.records()
        self.assertEqual(
            [(t.title, best, now) for t, best, now in records.weekly_streaks],
            [("Mow the lawn", 3, 3)],
        )
        self.assertEqual(
            [(t.title, best, now) for t, best, now in records.top_streaks],
            [("Stretch", 1, 1)],
            "a weekly duty's days aren't a daily streak",
        )

    def test_quest_records_follow_ticks_and_untick(self) -> None:
        state = import_quest(self.book.quest_board, QUEST)
        first = state.steps[0].id
        self.book.quest_board.tick(first)
        records = self.book.progress.quest_records()
        self.assertEqual((records.steps_done, records.steps_total, records.best_day), (1, 3, 1))
        self.book.quest_board.untick(first)
        self.assertEqual(self.book.progress.quest_records().steps_done, 0, "taken back")

    def test_the_phone_s_sections(self) -> None:
        sections = {s.heading: s for s in record_sections(self.book)}
        self.assertEqual(
            list(sections),
            [words.STREAKS, words.TASK_STREAKS, words.WEEKLY_STREAKS, words.BESTS, words.QUESTS],
        )
        self.assertEqual(sections[words.QUESTS].lines, (), "no quests yet")
        self.assertIn("Journal streak", dict(sections[words.STREAKS].lines))
        state = import_quest(self.book.quest_board, QUEST)
        for item in state.steps:
            self.book.quest_board.tick(item.id)
        quests = dict(record_sections(self.book)[-1].lines)
        self.assertEqual(
            quests["Quests finished"],
            f"1 quest  ·  {self.book.progress.quest_records().xp:,} XP earned",
        )
        self.assertEqual(quests["Launch the coffee cart"], "Finished today")


if __name__ == "__main__":
    unittest.main()
