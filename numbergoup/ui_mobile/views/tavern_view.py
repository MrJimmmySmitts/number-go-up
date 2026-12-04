"""The Tavern tab: coin and takings with Collect, the Garden, and the hearth fire.

Only the Tavern's idle parts are here; the active games and upgrades are on the
computer. The words come from :mod:`numbergoup.wording`, as on the desktop.
"""

from __future__ import annotations

from datetime import timedelta

import flet as ft

from numbergoup.games.garden import Seed
from numbergoup.service.garden import GardenState, PlotState
from numbergoup.service.hearth import HearthState
from numbergoup.service.taproom import TaproomState
from numbergoup.ui_mobile.views.host import ScreenHost
from numbergoup.wording.garden import GARDEN_ICON, SEED_ICONS, harvest_text
from numbergoup.wording.hearth import HEARTH_ICON, OUT_ICON, fire_text, level_text
from numbergoup.wording.taproom import (
    TAVERN_ICON,
    blessing_text,
    blueprints_text,
    coin_text,
    duration_text,
    fittings_text,
    rate_text,
    takings_text,
    tier_text,
    trophies_text,
    warmth_text,
)

ON_THE_COMPUTER = "The Forge, Library, Observatory, board and upgrades are on the computer."


def materials_text(state: TaproomState) -> str:
    """Return what the games have made for upgrades, on one line."""
    return "  ·  ".join(
        (
            fittings_text(state.fittings),
            blueprints_text(state.blueprints),
            trophies_text(state.trophies),
            warmth_text(state.warmth),
        )
    )


def plot_text(plot: PlotState) -> str:
    """Return how a plot is doing, such as ``Mint: ready in 2h 10m``."""
    if plot.seed is None:
        return f"Plot {plot.plot + 1}: empty"
    if plot.ready:
        return f"{SEED_ICONS[plot.seed]} {plot.seed.label}: ready to harvest"
    return f"{SEED_ICONS[plot.seed]} {plot.seed.label}: ready in {duration_text(plot.ready_in)}"


def next_plot_text(garden: GardenState) -> str:
    """Return when the next plot opens (empty once they all are)."""
    locked = [plot for plot in garden.plots if not plot.open]
    if not locked:
        return ""
    return f"Another plot opens at Vigour level {locked[0].opens_at}."


class TavernScreen:
    """The Tavern tab; :meth:`refresh` redraws it from the open profile."""

    def __init__(self, host: ScreenHost) -> None:
        """Build the (empty) screen; call :meth:`refresh` to fill it."""
        self.host = host
        self.control = ft.ListView(expand=True, spacing=10, padding=16)
        self.collect_button = ft.FilledButton(
            "Collect", icon=ft.Icons.SAVINGS, on_click=self._collect
        )
        self.harvest_button = ft.FilledButton(
            "Harvest", icon=ft.Icons.GRASS, on_click=self._harvest
        )
        self.stoke_button = ft.FilledButton(
            "Stoke", icon=ft.Icons.LOCAL_FIRE_DEPARTMENT, on_click=self._stoke
        )

    def refresh(self) -> None:
        """Redraw everything from the open profile."""
        tavern = self.host.companion.tavern()
        self.control.controls = [
            self._taproom(tavern.taproom),
            _heading(f"{GARDEN_ICON} The Garden", self.host.colours.muted),
            self._garden(tavern.garden),
            _heading(f"{HEARTH_ICON} The hearth", self.host.colours.muted),
            self._hearth(tavern.hearth),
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
        blessing = blessing_text(state)
        if blessing:
            lines.append(ft.Text(f"The stars: {blessing}", size=12, color=colours.muted))
        lines += [
            ft.Text(materials_text(state), size=12, color=colours.muted),
            ft.Row([self.collect_button], alignment=ft.MainAxisAlignment.END),
        ]
        return _card(ft.Column(lines, spacing=6), colours.primary_soft)

    def _garden(self, garden: GardenState) -> ft.Control:
        colours = self.host.colours
        self.harvest_button.disabled = garden.ready == 0
        self.harvest_button.content = f"Harvest ({garden.ready})" if garden.ready else "Harvest"
        seeds = [item.seed for item in garden.seeds if item.reason is None]
        rows: list[ft.Control] = [
            ft.Text(
                f"Vigour level {garden.vigour_level}  ·  kitchen +{garden.kitchen_bonus:.0%}",
                size=12,
                color=colours.muted,
            )
        ]
        rows += [self._plot(plot, seeds) for plot in garden.plots if plot.open]
        upcoming = next_plot_text(garden)
        if upcoming:
            rows.append(ft.Text(upcoming, size=12, color=colours.faint))
        rows.append(ft.Row([self.harvest_button], alignment=ft.MainAxisAlignment.END))
        return _card(ft.Column(rows, spacing=8), colours.surface, colours.border)

    def _plot(self, plot: PlotState, seeds: list[Seed]) -> ft.Control:
        colours = self.host.colours
        parts: list[ft.Control] = [ft.Text(plot_text(plot), size=14)]
        if plot.seed is None:
            parts.append(
                ft.Row(
                    [
                        ft.OutlinedButton(
                            f"{SEED_ICONS[seed]} {seed.label}",
                            on_click=lambda _event, seed=seed: self._plant(plot.plot, seed),
                        )
                        for seed in seeds
                    ],
                    wrap=True,
                    spacing=6,
                )
            )
        else:
            parts.append(
                ft.ProgressBar(
                    value=plot.progress,
                    color=colours.green,
                    bgcolor=colours.track,
                    bar_height=6,
                    border_radius=3,
                )
            )
        return ft.Column(parts, spacing=4)

    def _hearth(self, state: HearthState) -> ft.Control:
        colours = self.host.colours
        icon = HEARTH_ICON if state.burning else OUT_ICON
        return _card(
            ft.Column(
                [
                    ft.Text(f"{icon} {fire_text(state)}", size=14),
                    ft.ProgressBar(
                        value=state.fraction,
                        color=colours.amber,
                        bgcolor=colours.track,
                        bar_height=6,
                        border_radius=3,
                    ),
                    ft.Text(level_text(state), size=12, color=colours.muted),
                    ft.Text(warmth_text(state.warmth), size=12, color=colours.muted),
                    ft.Row([self.stoke_button], alignment=ft.MainAxisAlignment.END),
                ],
                spacing=6,
            ),
            colours.surface,
            colours.border,
        )

    # ----- actions -----

    def _collect(self, _event: object = None) -> None:
        coin: list[int] = []
        if self.host.attempt(lambda: coin.append(self.host.companion.collect())):
            if coin[0]:
                self.host.toast(f"Collected {coin_text(coin[0])} from the Taproom.")
            else:
                self.host.toast("Nothing to collect yet.")
        self.refresh()

    def _plant(self, plot: int, seed: Seed) -> None:
        if self.host.attempt(lambda: self.host.companion.plant(plot, seed)):
            self.host.toast(f"Planted {seed.label.lower()}.")
        self.refresh()

    def _harvest(self, _event: object = None) -> None:
        seeds: list[list[Seed]] = []
        if self.host.attempt(lambda: seeds.append(self.host.companion.harvest_all())):
            self.host.toast(harvest_text(seeds[0]) if seeds[0] else "Nothing is ready yet.")
        self.refresh()

    def _stoke(self, _event: object = None) -> None:
        burns: list[timedelta] = []
        if self.host.attempt(lambda: burns.append(self.host.companion.stoke())):
            self.host.toast(f"The fire is stoked: it burns for {duration_text(burns[0])}.")
        self.refresh()


def _card(content: ft.Control, colour: str, border: str = "") -> ft.Control:
    return ft.Container(
        content=content,
        padding=14,
        border_radius=14,
        bgcolor=colour,
        border=ft.Border.all(1, border) if border else None,
    )


def _heading(text: str, colour: str) -> ft.Control:
    return ft.Text(text.upper(), size=11, weight=ft.FontWeight.W_700, color=colour)
