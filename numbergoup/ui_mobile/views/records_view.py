"""The Records tab: Bests, Numbers, Charts and Secrets.

**Bests** has the streaks (every day, the journal, the Quest Board, each task's and each
weekly duty's), the personal bests, the Quest Board's records and the Side Quest games'
bests; **Numbers** has everything counted: the words written, when things get done and
the totals (:mod:`numbergoup.pocket.records`); **Charts** has the desktop's charts over
30 days, 12 months or all time (:mod:`numbergoup.ui_mobile.views.bar_chart`); **Secrets**
the secrets found. A switch at the top picks one.
"""

from __future__ import annotations

import flet as ft

from numbergoup.design import LABEL_SMALL, SPACE_L, SPACE_XS
from numbergoup.domain.charts import Chart, Period
from numbergoup.pocket.records import Section
from numbergoup.ui_mobile.views.bar_chart import ChartCard
from numbergoup.ui_mobile.views.host import ScreenHost
from numbergoup.ui_mobile.views.steady_rows import SteadyRows
from numbergoup.wording.charts import PERIOD_TIPS, PERIODS
from numbergoup.wording.numbers import BESTS, CHARTS, NUMBERS, SECRETS, TAB_TIPS, TABS

PHONE_WIDTH = 360
"""A phone's width in pixels, for a chart drawn before the page says its own."""


class RecordsScreen:
    """The Records tab; :meth:`refresh` redraws it from the open profile."""

    def __init__(self, host: ScreenHost) -> None:
        """Build the (empty) screen, on Bests."""
        self.host = host
        self.tab = BESTS
        self.period = Period.DAYS
        self.cards: dict[str, ChartCard] = {}
        """Each chart's card, by its key, kept so a redraw sends only what changed."""
        self.control = ft.ListView(expand=True, spacing=0, padding=SPACE_L)
        self.rows = SteadyRows(self.control)  # (a redraw sends only what changed)

    def refresh(self) -> None:
        """Redraw the tab showing from the open profile."""
        companion = self.host.companion
        switch = ft.SegmentedButton(
            segments=[
                ft.Segment(value=key, label=name, tooltip=TAB_TIPS[key])
                for key, name in TABS.items()
            ],
            selected=[self.tab],
            show_selected_icon=False,
        )
        switch.on_change = lambda _e: self.show_tab(switch.selected[0])
        if self.tab == CHARTS:
            shown = [self._period_switch(), *self._charts(companion.charts(self.period))]
        else:
            listed = {NUMBERS: companion.numbers, SECRETS: companion.secrets}
            sections = listed.get(self.tab, companion.records)()
            shown = [control for section in sections for control in self._section(section)]
        self.rows.show([switch, *shown])
        self.host.page.update()

    def show_tab(self, tab: str) -> None:
        """Show Bests, Numbers, Charts or Secrets."""
        self.tab = tab if tab in TABS else BESTS
        self.refresh()

    def show_period(self, period: Period) -> None:
        """Chart ``period``: the last 30 days, 12 months, or all time."""
        self.period = period
        self.refresh()

    def _period_switch(self) -> ft.Control:
        switch = ft.SegmentedButton(
            segments=[
                ft.Segment(value=period.value, label=name, tooltip=PERIOD_TIPS[period])
                for period, name in PERIODS.items()
            ],
            selected=[self.period.value],
            show_selected_icon=False,
        )
        switch.on_change = lambda _e: self.show_period(Period(switch.selected[0]))
        return ft.Container(switch, padding=ft.Padding.only(top=SPACE_L))

    def _charts(self, charts: list[Chart]) -> list[ft.Control]:
        """Return each chart's card, kept from the last redraw where it was shown then."""
        width = self.host.page.width
        if not isinstance(width, int | float) or width <= 0:  # (not laid out yet)
            width = PHONE_WIDTH
        room = width - 2 * SPACE_L
        cards: dict[str, ChartCard] = {}
        for chart in charts:
            card = self.cards.get(chart.key)
            if card is None:
                card = ChartCard(chart, self.host.colours, room)
            else:
                card.show(chart)
            cards[chart.key] = card
        self.cards = cards
        return [card.control for card in cards.values()]

    def _section(self, section: Section) -> list[ft.Control]:
        """Return a section's heading, then its lines (or what it says while it has none)."""
        colours = self.host.colours
        heading = ft.Container(
            ft.Text(
                section.heading,
                size=LABEL_SMALL.size,
                weight=ft.FontWeight.W_700,
                color=colours.muted,
            ),
            padding=ft.Padding.only(top=SPACE_L, bottom=SPACE_XS),
        )
        if not section.lines:
            return [heading, ft.Text(section.empty, color=colours.muted)]
        return [
            heading,
            *(
                ft.ListTile(
                    title=ft.Text(label),
                    trailing=ft.Text(value, color=colours.muted),
                    dense=True,
                )
                for label, value in section.lines
            ),
        ]
