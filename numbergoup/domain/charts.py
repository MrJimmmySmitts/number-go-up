"""Records' charts as numbers: the time buckets, and what falls in each (no toolkit).

A chart is a row of buckets (days, months or years) with one or more series of values,
each value what fell in that bucket. The service (:mod:`numbergoup.service.charts`) reads
the rows; the wording names the buckets and series; the window draws them.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from enum import Enum


class Period(Enum):
    """How far back the charts look, and so how big a bucket is."""

    DAYS = "days"
    """The last 30 days, a day each."""
    MONTHS = "months"
    """The last 12 months, a month each."""
    ALL = "all"
    """Everything: a month each, or a year each past :data:`MONTHS_BEFORE_YEARS` months."""


DAYS_SHOWN = 30
MONTHS_SHOWN = 12
MONTHS_BEFORE_YEARS = 36
"""All time is shown by month up to three years, then by year (bars stay wide enough)."""


class Step(Enum):
    """A bucket's size."""

    DAY = "day"
    MONTH = "month"
    YEAR = "year"


@dataclass(frozen=True)
class Bucket:
    """One bar's span of days, ``first`` to ``last``, both included."""

    first: date
    last: date
    step: Step


class Shape(Enum):
    """How a chart's series are drawn against each other."""

    SINGLE = "single"
    """One series, one bar a bucket."""
    STACKED = "stacked"
    """Parts of a whole: the series stacked into one bar a bucket."""
    GROUPED = "grouped"
    """Things to compare: the series side by side in each bucket."""


@dataclass(frozen=True)
class Series:
    """One series: its key (a stat, a rarity, a goal's name...) and a value per bucket."""

    key: str
    values: tuple[float, ...]


@dataclass(frozen=True)
class Chart:
    """One chart: what it shows (``key``), how, its buckets and series."""

    key: str
    shape: Shape
    buckets: tuple[Bucket, ...]
    series: tuple[Series, ...]
    money: bool = False
    """Whether the values are cents (written as money)."""

    @property
    def empty(self) -> bool:
        """Whether there's nothing to draw: every value is 0."""
        return not any(value for series in self.series for value in series.values)

    def total(self, index: int) -> float:
        """Return the values in bucket ``index``, added up."""
        return sum(series.values[index] for series in self.series)


def _month_start(day: date) -> date:
    return day.replace(day=1)


def _next_month(day: date) -> date:
    return date(day.year + (day.month == 12), day.month % 12 + 1, 1)


def _months_back(day: date, count: int) -> date:
    """Return the first of the month ``count`` months before ``day``'s."""
    index = day.year * 12 + day.month - 1 - count
    return date(index // 12, index % 12 + 1, 1)


def buckets(period: Period, today: date, first: date | None = None) -> tuple[Bucket, ...]:
    """Return the buckets for ``period`` up to ``today``; ``first`` is the first day with data.

    All time starts at ``first``'s month (or this month, with no data), by month, or by year
    once that would be more than :data:`MONTHS_BEFORE_YEARS` bars.
    """
    if period is Period.DAYS:
        return tuple(
            Bucket(day, day, Step.DAY)
            for day in (today - timedelta(days=back) for back in range(DAYS_SHOWN - 1, -1, -1))
        )
    if period is Period.MONTHS:
        start = _months_back(today, MONTHS_SHOWN - 1)
    else:
        start = _month_start(min(first or today, today))
        if (today.year - start.year) * 12 + today.month - start.month >= MONTHS_BEFORE_YEARS:
            return tuple(
                Bucket(date(year, 1, 1), date(year, 12, 31), Step.YEAR)
                for year in range(start.year, today.year + 1)
            )
    found: list[Bucket] = []
    while start <= today:
        after = _next_month(start)
        found.append(Bucket(start, after - timedelta(days=1), Step.MONTH))
        start = after
    return tuple(found)


def index_of(spans: tuple[Bucket, ...], day: date) -> int | None:
    """Return the index of the bucket ``day`` falls in, or ``None`` if none does."""
    if not spans or day < spans[0].first or day > spans[-1].last:
        return None
    for index, bucket in enumerate(spans):  # at most 36 buckets
        if bucket.first <= day <= bucket.last:
            return index
    return None


def sums(
    spans: tuple[Bucket, ...], rows: Iterable[tuple[date, str, float]], keys: Iterable[str]
) -> tuple[Series, ...]:
    """Add up ``rows`` of ``(day, key, amount)`` into a series for each of ``keys``, in order.

    Rows outside the buckets, or with another key, are left out.
    """
    order = list(keys)
    totals = {key: [0.0] * len(spans) for key in order}
    for day, key, amount in rows:
        at = index_of(spans, day)
        if at is not None and key in totals:
            totals[key][at] += amount
    return tuple(Series(key, tuple(totals[key])) for key in order)


def running(
    spans: tuple[Bucket, ...], rows: Iterable[tuple[date, str, float]], keys: Iterable[str]
) -> tuple[Series, ...]:
    """Like :func:`sums`, but each value is everything up to that bucket's end (a total so far).

    Rows from before the first bucket count from the start.
    """
    order = list(keys)
    totals = {key: [0.0] * len(spans) for key in order}
    if not spans:
        return tuple(Series(key, ()) for key in order)
    for day, key, amount in rows:
        if key not in totals or day > spans[-1].last:
            continue
        at = index_of(spans, day)
        for index in range(0 if at is None else at, len(spans)):
            totals[key][index] += amount
    return tuple(Series(key, tuple(totals[key])) for key in order)


def nice_top(highest: float) -> tuple[float, float]:
    """Return a round top for an axis over ``highest``, and the step between its lines.

    About four lines, a step of 1, 2, 2.5 or 5 times a power of ten (never under 1, as
    everything charted is counted in whole things): 0 to 312 is 0 to 400 by 100.
    """
    if highest <= 0:
        return 4.0, 1.0
    power = 10 ** math.floor(math.log10(highest / 4))
    step = next(f * power for f in (1, 2, 2.5, 5, 10) if f * power * 4 >= highest)
    step = max(step, 1.0)
    return math.ceil(highest / step) * step, step
