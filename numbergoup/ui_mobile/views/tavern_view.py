"""The Tavern tab: coin and takings, with Collect, then the six games.

Each game shows its record; those built for the phone so far have Play, the
rest say they're on the computer for now. The upgrades are on the computer.
The words come from :mod:`numbergoup.wording`, as on the desktop.
"""

from __future__ import annotations

import flet as ft

from numbergoup.games.cabinets import Cabinet
from numbergoup.palette import skill_colour
from numbergoup.service.taproom import TaproomState
from numbergoup.ui_mobile.arcade.shelf import ON_THE_COMPUTER as GAME_ON_THE_COMPUTER
from numbergoup.ui_mobile.arcade.shelf import on_phone
from numbergoup.ui_mobile.tavern import Tavern
from numbergoup.ui_mobile.views.host import ScreenHost
from numbergoup.wording.arcade import record_note
from numbergoup.wording.shed import shed_note
from numbergoup.wording.taproom import (
    GAME_ICONS,
    TAVERN_ICON,
    coin_text,
    rate_text,
    takings_text,
    tier_text,
)

ON_THE_COMPUTER = "The Taproom's upgrades are on the computer."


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
            ft.Text("Games", size=16, weight=ft.FontWeight.W_700),
            *(self._game(cabinet, tavern) for cabinet in Cabinet),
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

    def _game(self, cabinet: Cabinet, tavern: Tavern) -> ft.Control:
        colours = self.host.colours
        ready = on_phone(cabinet)
        shed = cabinet is Cabinet.SHED
        note = shed_note(tavern.shed) if shed else record_note(tavern.scores, cabinet)
        if not ready:
            note = f"{note}  ·  {GAME_ON_THE_COMPUTER}"
        words = ft.Column(
            [
                ft.Text(
                    f"{GAME_ICONS[cabinet]} {cabinet.label}", size=15, weight=ft.FontWeight.W_600
                ),
                ft.Text(
                    f"{cabinet.stat.label} game",
                    size=11,
                    color=skill_colour(cabinet.stat, colours),
                ),
                ft.Text(note, size=11, color=colours.muted),
            ],
            spacing=2,
            expand=True,
        )
        play = ft.FilledButton(
            "Play",
            disabled=not ready,
            on_click=lambda _e, chosen=cabinet: self.host.show_game(chosen),
        )
        row = ft.Row([words, play], vertical_alignment=ft.CrossAxisAlignment.CENTER)
        return _card(row, colours.surface, colours.border)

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
