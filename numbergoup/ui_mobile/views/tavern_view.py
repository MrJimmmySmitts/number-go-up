"""The Tavern tab: coin and takings, with Collect.

Only the Taproom's takings are here; the games and upgrades are on the
computer. The words come from :mod:`numbergoup.wording`, as on the desktop.
"""

from __future__ import annotations

import flet as ft

from numbergoup.service.taproom import TaproomState
from numbergoup.ui_mobile.views.host import ScreenHost
from numbergoup.wording.taproom import TAVERN_ICON, coin_text, rate_text, takings_text, tier_text

ON_THE_COMPUTER = "The games and the Taproom's upgrades are on the computer."


class TavernScreen:
    """The Tavern tab; :meth:`refresh` redraws it from the open profile."""

    def __init__(self, host: ScreenHost) -> None:
        """Build the (empty) screen; call :meth:`refresh` to fill it."""
        self.host = host
        self.control = ft.ListView(expand=True, spacing=10, padding=16)
        self.collect_button = ft.FilledButton(
            "Collect", icon=ft.Icons.SAVINGS, on_click=self._collect
        )

    def refresh(self) -> None:
        """Redraw everything from the open profile."""
        tavern = self.host.companion.tavern()
        self.control.controls = [
            self._taproom(tavern.taproom),
            ft.Text(ON_THE_COMPUTER, size=12, color=self.host.colours.faint),
        ]
        self.host.page.update()

    # ----- parts -----

    def _taproom(self, state: TaproomState) -> ft.Control:
        colours = self.host.colours
        self.collect_button.disabled = state.waiting <= 0
        lines: list[ft.Control] = [
            ft.Text(f"{TAVERN_ICON} {coin_text(state.coin)}", size=22, weight=ft.FontWeight.W_700),
            ft.Text(tier_text(state), size=12, color=colours.muted),
            ft.ProgressBar(
                value=state.fraction,
                color=colours.amber,
                bgcolor=colours.track,
                bar_height=8,
                border_radius=4,
            ),
            ft.Text(takings_text(state), size=13),
            ft.Text(rate_text(state), size=12, color=colours.muted),
        ]
        lines.append(ft.Row([self.collect_button], alignment=ft.MainAxisAlignment.END))
        return _card(ft.Column(lines, spacing=6), colours.primary_soft)

    # ----- actions -----

    def _collect(self, _event: object = None) -> None:
        coin: list[int] = []
        if self.host.attempt(lambda: coin.append(self.host.companion.collect())):
            if coin[0]:
                self.host.toast(f"Collected {coin_text(coin[0])} from the Taproom.")
            else:
                self.host.toast("Nothing to collect yet.")
        self.refresh()


def _card(content: ft.Control, colour: str, border: str = "") -> ft.Control:
    return ft.Container(
        content=content,
        padding=14,
        border_radius=14,
        bgcolor=colour,
        border=ft.Border.all(1, border) if border else None,
    )
