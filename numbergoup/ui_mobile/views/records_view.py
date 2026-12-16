"""The Records tab: every record in one place, in sections.

The streaks (every day, the journal, the Quest Board, each task's and each weekly
duty's), the personal bests, the Quest Board's records and the Side Quest games'
bests, each section under its heading (:mod:`numbergoup.pocket.records`).
"""

from __future__ import annotations

import flet as ft

from numbergoup.design import LABEL_SMALL, SPACE_L, SPACE_XS
from numbergoup.pocket.records import Section
from numbergoup.ui_mobile.views.host import ScreenHost


class RecordsScreen:
    """The Records tab; :meth:`refresh` redraws it from the open profile."""

    def __init__(self, host: ScreenHost) -> None:
        """Build the (empty) screen."""
        self.host = host
        self.control = ft.ListView(expand=True, spacing=0, padding=SPACE_L)

    def refresh(self) -> None:
        """Redraw from the open profile."""
        self.control.controls = [
            control
            for section in self.host.companion.records()
            for control in self._section(section)
        ]
        self.host.page.update()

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
