"""The Records tab: Bests and Numbers, each in sections.

**Bests** has the streaks (every day, the journal, the Quest Board, each task's and each
weekly duty's), the personal bests, the Quest Board's records and the Side Quest games'
bests; **Numbers** has everything counted: the words written, when things get done and
the totals (:mod:`numbergoup.pocket.records`). A switch at the top picks one.
"""

from __future__ import annotations

import flet as ft

from numbergoup.design import LABEL_SMALL, SPACE_L, SPACE_XS
from numbergoup.pocket.records import Section
from numbergoup.ui_mobile.views.host import ScreenHost
from numbergoup.ui_mobile.views.steady_rows import SteadyRows
from numbergoup.wording.numbers import BESTS, NUMBERS, PHONE_TABS, SECRETS


class RecordsScreen:
    """The Records tab; :meth:`refresh` redraws it from the open profile."""

    def __init__(self, host: ScreenHost) -> None:
        """Build the (empty) screen, on Bests."""
        self.host = host
        self.tab = BESTS
        self.control = ft.ListView(expand=True, spacing=0, padding=SPACE_L)
        self.rows = SteadyRows(self.control)  # (a redraw sends only what changed)

    def refresh(self) -> None:
        """Redraw the tab showing from the open profile."""
        companion = self.host.companion
        shown = {NUMBERS: companion.numbers, SECRETS: companion.secrets}
        sections = shown.get(self.tab, companion.records)()
        switch = ft.SegmentedButton(
            segments=[ft.Segment(value=key, label=name) for key, name in PHONE_TABS.items()],
            selected=[self.tab],
            show_selected_icon=False,
        )
        switch.on_change = lambda _e: self.show_tab(switch.selected[0])
        self.rows.show(
            [switch, *(control for section in sections for control in self._section(section))]
        )
        self.host.page.update()

    def show_tab(self, tab: str) -> None:
        """Show Bests, Numbers or Secrets."""
        self.tab = tab if tab in PHONE_TABS else BESTS
        self.refresh()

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
