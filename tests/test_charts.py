"""Records' charts: the buckets, the sums, the service over a real book, and the words."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("NUMBERGOUP_SILENT", "1")

from numbergoup.domain.charts import (
    Bucket,
    Chart,
    Period,
    Series,
    Shape,
    Step,
    buckets,
    index_of,
    nice_top,
    running,
    sums,
)
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.service import charts as keys
from numbergoup.service.book import Book
from numbergoup.storage.database import Database
from numbergoup.wording import charts as words

TODAY = date(2026, 12, 17)


class BucketTests(unittest.TestCase):
    def test_thirty_days_end_today(self) -> None:
        spans = buckets(Period.DAYS, TODAY)
        self.assertEqual(len(spans), 30)
        self.assertEqual((spans[0].first, spans[-1].last), (date(2026, 11, 18), TODAY))
        self.assertTrue(all(span.step is Step.DAY for span in spans))

    def test_twelve_months_end_with_this_one(self) -> None:
        spans = buckets(Period.MONTHS, TODAY)
        self.assertEqual(len(spans), 12)
        self.assertEqual(spans[0].first, date(2026, 1, 1))
        self.assertEqual(
            (spans[-1].first, spans[-1].last), (date(2026, 12, 1), date(2026, 12, 31))
        )
        self.assertEqual(buckets(Period.MONTHS, date(2027, 1, 5))[0].first, date(2026, 2, 1))

    def test_all_time_is_months_then_years(self) -> None:
        self.assertEqual(buckets(Period.ALL, TODAY), buckets(Period.ALL, TODAY, TODAY))
        self.assertEqual(len(buckets(Period.ALL, TODAY)), 1, "no data: just this month")
        months = buckets(Period.ALL, TODAY, date(2025, 3, 9))
        self.assertEqual((len(months), months[0].first), (22, date(2025, 3, 1)))
        years = buckets(Period.ALL, TODAY, date(2023, 12, 1))
        self.assertEqual([span.first.year for span in years], [2023, 2024, 2025, 2026])
        self.assertTrue(all(span.step is Step.YEAR for span in years))
        future = buckets(Period.ALL, TODAY, TODAY + timedelta(days=40))
        self.assertEqual(len(future), 1, "a day after today (a wrong clock) starts nothing early")

    def test_finding_and_adding_up(self) -> None:
        spans = buckets(Period.DAYS, TODAY)
        self.assertEqual(index_of(spans, TODAY), 29)
        self.assertIsNone(index_of(spans, TODAY + timedelta(days=1)))
        self.assertIsNone(index_of(spans, date(2020, 1, 1)))
        self.assertIsNone(index_of((), TODAY))
        rows = [
            (TODAY, "a", 2),
            (TODAY, "a", 3),
            (TODAY, "b", 1),
            (TODAY, "z", 9),
            (date(2020, 1, 1), "a", 50),
        ]
        found = sums(spans, rows, ["a", "b"])
        self.assertEqual([series.key for series in found], ["a", "b"])
        self.assertEqual(
            (found[0].values[-1], found[1].values[-1], sum(found[0].values)), (5, 1, 5)
        )

    def test_running_totals_count_from_the_start(self) -> None:
        spans = buckets(Period.MONTHS, TODAY)
        rows = [
            (date(2020, 1, 1), "g", 100),
            (date(2026, 6, 3), "g", 50),
            (date(2027, 1, 1), "g", 9),
        ]
        (series,) = running(spans, rows, ["g"])
        self.assertEqual((series.values[0], series.values[5], series.values[-1]), (100, 150, 150))
        self.assertEqual(running((), rows, ["g"]), (Series("g", ()),))

    def test_round_axis_tops(self) -> None:
        self.assertEqual(nice_top(312), (400, 100))
        self.assertEqual(nice_top(3), (3, 1))
        self.assertEqual(nice_top(9), (10, 2.5))
        self.assertEqual(nice_top(0), (4, 1))
        self.assertEqual(nice_top(0.4), (1, 1), "never a line under one whole thing")

    def test_a_chart_knows_its_totals(self) -> None:
        span = (Bucket(TODAY, TODAY, Step.DAY),)
        chart = Chart("x", Shape.STACKED, span, (Series("a", (2,)), Series("b", (3,))))
        self.assertEqual((chart.total(0), chart.empty), (5, False))
        self.assertTrue(Chart("x", Shape.SINGLE, span, (Series("a", (0,)),)).empty)


class BookChartsTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.database = Database(Path(self._dir.name) / "book.db")
        self.addCleanup(self.database.close)
        self.day = TODAY - timedelta(days=1)
        self.book = Book(self.database, clock=lambda: self.day)

    def chart(self, key: str, period: Period = Period.DAYS) -> Chart:
        return next(c for c in self.book.charts.charts(period, TODAY) if c.key == key)

    def test_tasks_xp_stats_rarity_and_words_by_day(self) -> None:
        run = self.book.tasks.add("Run", Rarity.RARE, [Skill.STRENGTH, Skill.CONSTITUTION])
        read = self.book.tasks.add("Read", Rarity.COMMON, [Skill.INTELLIGENCE])
        self.book.tasks.log(run.id)
        self.book.journal.add(self.day, "Ran along the beach today")
        self.day = TODAY
        self.book.tasks.log(run.id)
        self.book.tasks.log(read.id)
        charts = self.book.charts.charts(Period.DAYS, TODAY)
        self.assertEqual(
            [c.key for c in charts],
            [keys.TASKS, keys.XP, keys.STATS, keys.RARITY, keys.WORDS],
            "no Coffers charts before the Coffers are used",
        )
        tasks, xp, stats, rarity, journal = charts
        self.assertEqual(tasks.series[0].values[-2:], (2, 2), "writing logs the journal's task")
        self.assertEqual(xp.series[0].values[-2:], (stats.total(28), stats.total(29)))
        self.assertGreater(xp.series[0].values[-1], 0)
        by_stat = {s.key: s.values[-1] for s in stats.series}
        self.assertGreater(by_stat[Skill.INTELLIGENCE.value], 0)
        self.assertEqual(by_stat[Skill.WISDOM.value], 0)
        by_rarity = {s.key: s.values[-1] for s in rarity.series}
        self.assertEqual((by_rarity["rare"], by_rarity["common"]), (1, 1))
        self.assertEqual(journal.series[0].values[-2:], (5, 0))
        months = self.chart(keys.TASKS, Period.MONTHS)
        self.assertEqual(months.series[0].values[-1], 4)

    def test_the_coffers_charts_once_used(self) -> None:
        from numbergoup.domain.budget import Flow

        self.book.budget.add_category("Wages", Flow.INCOME, "3,000")
        self.book.budget.add_category("Rent", Flow.SPENDING, "1,000")
        self.book.budget.add_entry(TODAY, "Wages", "3,000")
        self.book.budget.add_entry(TODAY, "Rent", "1,000.50")
        for number in range(7):
            goal = self.book.goals.add_goal(f"Goal {number}", "1,000")
            self.book.goals.put_towards(
                goal.id, f"{10 * (number + 1)}", TODAY - timedelta(days=60)
            )
        money = self.chart(keys.MONEY)
        self.assertEqual((money.shape, money.money), (Shape.GROUPED, True))
        self.assertEqual([s.values[-1] for s in money.series], [300000, 100050])
        saved = self.chart(keys.SAVED)
        self.assertEqual(saved.series[0].key, "Goal 6", "the biggest first")
        self.assertEqual(saved.series[-1].key, keys.OTHER_GOALS)
        self.assertEqual(saved.series[-1].values[0], 1000 + 2000, "the two smallest, together")
        self.assertEqual(saved.total(0), saved.total(29), "saved before the 30 days still counts")


class WordingTests(unittest.TestCase):
    def test_bars_say_what_is_in_them(self) -> None:
        day = Bucket(TODAY, TODAY, Step.DAY)
        month = Bucket(date(2026, 12, 1), date(2026, 12, 31), Step.MONTH)
        year = Bucket(date(2026, 1, 1), date(2026, 12, 31), Step.YEAR)
        self.assertEqual(
            [words.bucket_label(b) for b in (day, month, year)], ["17", "Dec", "2026"]
        )
        self.assertEqual(words.bucket_title(day), "Thu 17 Dec 2026")
        self.assertEqual(words.bucket_title(month), "December 2026")
        stats = Chart(
            keys.STATS,
            Shape.STACKED,
            (day,),
            (Series("strength", (120,)), Series("wisdom", (0,)), Series("charisma", (3,))),
        )
        self.assertEqual(
            words.bar_tip(stats, 0),
            "Thu 17 Dec 2026\nStrength: 120 XP\nCharisma: 3 XP\nTotal: 123 XP",
        )
        empty = Chart(
            keys.STATS, Shape.STACKED, (day,), (Series("wisdom", (0,)), Series("charisma", (0,)))
        )
        self.assertEqual(words.bar_tip(empty, 0), "Thu 17 Dec 2026\nNothing")
        tasks = Chart(keys.TASKS, Shape.SINGLE, (day,), (Series(keys.TASKS, (1234,)),))
        self.assertEqual(words.bar_tip(tasks, 0), "Thu 17 Dec 2026\n1,234 tasks")
        self.assertEqual(words.legend_name(stats, "strength"), "STR")

    def test_money_and_axis_numbers(self) -> None:
        day = (Bucket(TODAY, TODAY, Step.DAY),)
        money = Chart(
            keys.MONEY,
            Shape.GROUPED,
            day,
            (Series(keys.INCOME, (300000,)), Series(keys.SPENDING, (100050,))),
            money=True,
        )
        self.assertEqual(
            words.bar_tip(money, 0), "Thu 17 Dec 2026\nIncome: 3,000.00\nSpending: 1,000.50"
        )
        self.assertEqual(words.axis_text(money, 250000), "2.5k")
        self.assertEqual(words.axis_text(money, 100000000), "1m")
        self.assertEqual(words.axis_text(money, 50000), "500")
        saved = Chart(
            keys.SAVED, Shape.STACKED, day, (Series("A very long goal name indeed", (1,)),)
        )
        self.assertEqual(words.legend_name(saved, saved.series[0].key), "A very long g…")
        self.assertEqual(words.series_name(saved, keys.OTHER_GOALS), "Other goals")
        for key in (
            keys.TASKS,
            keys.XP,
            keys.WORDS,
            keys.STATS,
            keys.RARITY,
            keys.MONEY,
            keys.SAVED,
        ):
            self.assertTrue(words.TITLES[key] and words.TIPS[key] and words.EMPTY[key])


if __name__ == "__main__":
    unittest.main()
