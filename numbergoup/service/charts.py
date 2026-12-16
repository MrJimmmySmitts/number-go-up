"""Records' charts: what's been done, earned, written and saved, over a period (no toolkit).

Read fresh each time the Charts tab is shown, like Records' Numbers, so the charts follow
every change and every sync with nothing of their own to keep.
"""

from __future__ import annotations

from collections import Counter
from datetime import date

from numbergoup.domain.charts import (
    Bucket,
    Chart,
    Period,
    Series,
    Shape,
    buckets,
    running,
    sums,
)
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.domain.words import count_words
from numbergoup.service.hub import Hub
from numbergoup.storage.chart_rows import ChartRows

TASKS, XP, STATS, RARITY, WORDS, MONEY, SAVED = (
    "tasks",
    "xp",
    "stats",
    "rarity",
    "words",
    "money",
    "saved",
)
"""Each chart's key, in the order they're shown."""
INCOME, SPENDING = "income", "spending"
OTHER_GOALS = ""
"""The key of the goals past :data:`GOALS_SHOWN`, added together."""
GOALS_SHOWN = 5


class ChartService:
    """Works out Records' charts."""

    def __init__(self, hub: Hub) -> None:
        """Work with ``hub``'s database."""
        self._rows = ChartRows(hub.database)

    def charts(self, period: Period, today: date) -> list[Chart]:
        """Return the charts for ``period`` up to ``today``.

        The Coffers' two are left out until the Coffers have been used.
        """
        spans = buckets(period, today, self._rows.first_day())
        first, last = spans[0].first, spans[-1].last
        awards = self._rows.awards(first, last)
        logs = self._rows.logs(first, last)
        done = sums(spans, ((day, TASKS, 1) for day, _rarity in logs), [TASKS])
        earned = sums(spans, ((day, XP, xp) for day, _stat, xp in awards), [XP])
        found = [
            Chart(TASKS, Shape.SINGLE, spans, done),
            Chart(XP, Shape.SINGLE, spans, earned),
            Chart(STATS, Shape.STACKED, spans, sums(spans, awards, [s.value for s in Skill])),
            Chart(
                RARITY,
                Shape.STACKED,
                spans,
                sums(spans, ((d, r, 1) for d, r in logs), [r.value for r in Rarity]),
            ),
            Chart(
                WORDS,
                Shape.SINGLE,
                spans,
                sums(
                    spans,
                    ((d, WORDS, count_words([t])) for d, t in self._rows.journal(first, last)),
                    [WORDS],
                ),
            ),
        ]
        if self._rows.keeps_money():
            money = sums(spans, self._rows.money(first, last), [INCOME, SPENDING])
            found.append(Chart(MONEY, Shape.GROUPED, spans, money, money=True))
            found.append(Chart(SAVED, Shape.STACKED, spans, self._saved(spans), money=True))
        return found

    def _saved(self, spans: tuple[Bucket, ...]) -> tuple[Series, ...]:
        """Each goal's savings so far at each bucket's end: the biggest few, then the rest."""
        rows = self._rows.saved(spans[-1].last)
        totals: Counter[str] = Counter()
        for _day, goal, cents in rows:
            totals[goal] += cents
        shown = [goal for goal, _cents in totals.most_common(GOALS_SHOWN)]
        rest = len(totals) > GOALS_SHOWN
        named = [(day, goal if goal in shown else OTHER_GOALS, cents) for day, goal, cents in rows]
        return running(spans, named, [*shown, *([OTHER_GOALS] if rest else [])])
