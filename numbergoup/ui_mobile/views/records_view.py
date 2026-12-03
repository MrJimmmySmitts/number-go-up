"""The Records tab: streaks, bests and totals."""

from __future__ import annotations

import flet as ft

from numbergoup.ui_mobile.views.host import ScreenHost


class RecordsScreen:
    """The Records tab; :meth:`refresh` redraws it from the open profile."""

    def __init__(self, host: ScreenHost) -> None:
        """Build the (empty) screen."""
        self.host = host
        self.control = ft.ListView(expand=True, spacing=0, padding=16)

    def refresh(self) -> None:
        """Redraw from the open profile."""
        colours = self.host.colours
        self.control.controls = [
            ft.ListTile(
                title=ft.Text(label),
                trailing=ft.Text(value, color=colours.muted),
                dense=True,
            )
            for label, value in self.host.companion.records()
        ]
        self.host.page.update()
