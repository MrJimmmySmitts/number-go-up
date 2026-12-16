"""The words on Records' charts: titles, the periods, each bar's label and its tooltip."""

from __future__ import annotations

from numbergoup.domain.charts import Bucket, Chart, Period, Step
from numbergoup.domain.money import format_amount
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.service.charts import (
    INCOME,
    MONEY,
    OTHER_GOALS,
    RARITY,
    SAVED,
    SPENDING,
    STATS,
    TASKS,
    WORDS,
    XP,
)

PERIODS = {Period.DAYS: "30 days", Period.MONTHS: "12 months", Period.ALL: "All time"}
PERIOD_TIPS = {
    Period.DAYS: "The last 30 days, a bar for each day",
    Period.MONTHS: "The last 12 months, a bar for each month",
    Period.ALL: "Everything since your first day, a bar for each month (or year)",
}

TITLES = {
    TASKS: "TASKS DONE",
    XP: "XP EARNED",
    STATS: "XP BY STAT",
    RARITY: "TASKS BY RARITY",
    WORDS: "JOURNAL WORDS",
    MONEY: "INCOME AND SPENDING",
    SAVED: "SAVED TOWARDS GOALS",
}
TIPS = {
    TASKS: "How many tasks you finished. The number that goes up.",
    XP: "The XP your tasks earned, streak bonuses and all.",
    STATS: "Where your XP went: each stat's share of every bar.",
    RARITY: "How hard the tasks you finished were, Common to Legendary.",
    WORDS: "The words you wrote in the journal.",
    MONEY: "What came in and what went out, from the Coffers.",
    SAVED: "Each goal's savings so far, as they grew.",
}
EMPTY = {
    TASKS: "Finish a task and it shows up here.",
    XP: "Finish a task and its XP shows up here.",
    STATS: "Finish a task and its stats show up here.",
    RARITY: "Finish a task and its rarity shows up here.",
    WORDS: "Write in the journal and your words are counted here.",
    MONEY: "Nothing came in or went out in these days.",
    SAVED: "Put something towards a goal and it shows up here.",
}
FLAVOUR = "A tavern tally, chalked on the wall."
"""A chart's tooltip away from its bars: every element has one (the design's rule)."""

LEGEND_LONGEST = 14
"""The most letters a name has in a legend (a goal's name can be 40)."""

_UNITS = {TASKS: "tasks", XP: "XP", STATS: "XP", RARITY: "tasks", WORDS: "words"}
_MONEY_NAMES = {INCOME: "Income", SPENDING: "Spending"}
_SINGLE_NAMES = {TASKS: "Tasks", XP: "XP", WORDS: "Words"}


def series_name(chart: Chart, key: str) -> str:
    """Return the name of ``chart``'s series ``key``, for its legend and tooltips."""
    if chart.key == STATS:
        return Skill(key).label
    if chart.key == RARITY:
        return Rarity(key).label
    if chart.key == MONEY:
        return _MONEY_NAMES.get(key, key)
    if chart.key == SAVED:
        return "Other goals" if key == OTHER_GOALS else key
    return _SINGLE_NAMES.get(key, key)


def legend_name(chart: Chart, key: str) -> str:
    """Return series ``key``'s name in ``chart``'s legend: short enough for a row of them."""
    if chart.key == STATS:
        return Skill(key).short
    name = series_name(chart, key)
    return name if len(name) <= LEGEND_LONGEST else name[: LEGEND_LONGEST - 1] + "…"


def value_text(chart: Chart, value: float) -> str:
    """Return ``value`` as ``chart`` counts it: money, or a number and its unit."""
    if chart.money:
        return format_amount(round(value))
    return f"{round(value):,} {_UNITS.get(chart.key, '')}".rstrip()


def axis_text(chart: Chart, value: float) -> str:
    """Return an axis line's number, short: money without its cents, ``1.2k`` for 1,200."""
    amount = value / 100 if chart.money else value
    if amount >= 1_000_000:
        text = f"{amount / 1_000_000:.1f}".removesuffix(".0") + "m"
    elif amount >= 1_000:
        text = f"{amount / 1_000:.1f}".removesuffix(".0") + "k"
    else:
        text = f"{amount:.0f}"
    return text


def bucket_label(bucket: Bucket) -> str:
    """Return a bar's label under the chart: ``17``, ``Dec`` or ``2026``."""
    if bucket.step is Step.DAY:
        return str(bucket.first.day)
    if bucket.step is Step.MONTH:
        return f"{bucket.first:%b}"
    return str(bucket.first.year)


def bucket_title(bucket: Bucket) -> str:
    """Return a bar's span in full, for its tooltip: ``Thu 17 Dec 2026``, ``December 2026``."""
    if bucket.step is Step.DAY:
        return f"{bucket.first:%a} {bucket.first.day} {bucket.first:%b %Y}"
    if bucket.step is Step.MONTH:
        return f"{bucket.first:%B %Y}"
    return str(bucket.first.year)


def bar_tip(chart: Chart, index: int) -> str:
    """Return the tooltip of ``chart``'s bucket ``index``: its span, then what's in it."""
    lines = [bucket_title(chart.buckets[index])]
    if len(chart.series) == 1:
        lines.append(value_text(chart, chart.series[0].values[index]))
        return "\n".join(lines)
    for series in chart.series:
        if series.values[index]:
            lines.append(
                f"{series_name(chart, series.key)}: {value_text(chart, series.values[index])}"
            )
    if len(lines) == 1:
        lines.append("Nothing")
    elif chart.key in (STATS, RARITY):
        lines.append(f"Total: {value_text(chart, chart.total(index))}")
    return "\n".join(lines)
