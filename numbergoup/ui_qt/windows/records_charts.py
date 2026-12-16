"""Records' Charts tab (Qt): a period to look over, then each chart under its heading."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtWidgets import QVBoxLayout

from numbergoup.design import SPACE_S
from numbergoup.domain.charts import Chart, Period
from numbergoup.palette import Palette
from numbergoup.ui_qt.widgets.bar_chart import BarChartView
from numbergoup.ui_qt.widgets.view_switch import ViewSwitch
from numbergoup.ui_qt.windows.records_parts import label
from numbergoup.wording import charts as words
from numbergoup.wording.chart_colours import chart_colours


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
