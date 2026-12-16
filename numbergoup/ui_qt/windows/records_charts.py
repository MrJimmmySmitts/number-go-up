"""Records' Charts tab (Qt): a period to look over, then each chart under its heading."""

from __future__ import annotations

from collections.abc import Callable
from itertools import cycle

from PySide6.QtWidgets import QVBoxLayout

from numbergoup.design import SPACE_S, roles
from numbergoup.domain.charts import Chart, Period
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.palette import Palette, rarity_colour, stat_colour
from numbergoup.service.charts import INCOME, MONEY, RARITY, SAVED, SPENDING, STATS, WORDS, XP
from numbergoup.ui_qt.widgets.bar_chart import BarChartView
from numbergoup.ui_qt.widgets.view_switch import ViewSwitch
from numbergoup.ui_qt.windows.records_parts import label
from numbergoup.wording import charts as words


def chart_colours(chart: Chart, palette: Palette) -> dict[str, str]:
    """Return a colour for each of ``chart``'s series: the stats' and rarities' own, and so on."""
    colours = roles(palette)
    if chart.key == STATS:
        return {skill.value: stat_colour(skill, palette) for skill in Skill}
    if chart.key == RARITY:
        return {rarity.value: rarity_colour(rarity, palette) for rarity in Rarity}
    if chart.key == MONEY:
        return {INCOME: colours.success, SPENDING: colours.danger}
    if chart.key == SAVED:
        tones = cycle(
            (
                colours.accent,
                colours.success,
                colours.special,
                colours.warning,
                rarity_colour(Rarity.RARE, palette),
                colours.muted,
            )
        )
        return {series.key: next(tones) for series in chart.series}
    single = {XP: colours.success, WORDS: colours.special}
    return {series.key: single.get(chart.key, colours.accent) for series in chart.series}


def period_switch(period: Period, choose: Callable[[Period], None]) -> ViewSwitch:
    """Return the switch between 30 days, 12 months and all time, with ``period`` on."""
    switch = ViewSwitch(
        period.value,
        {key.value: name for key, name in words.PERIODS.items()},
        {key.value: tip for key, tip in words.PERIOD_TIPS.items()},
    )
    switch.chosen.connect(lambda value: choose(Period(value)))
    return switch


def add_charts(column: QVBoxLayout, charts: list[Chart], palette: Palette) -> list[BarChartView]:
    """Add each of ``charts`` to ``column`` under its heading; return the views."""
    views = []
    for chart in charts:
        column.addSpacing(SPACE_S)
        heading = label(words.TITLES[chart.key], "tiny")
        heading.setToolTip(words.TIPS[chart.key])
        column.addWidget(heading)
        view = BarChartView(chart, chart_colours(chart, palette), palette)
        column.addWidget(view)
        views.append(view)
    return views
