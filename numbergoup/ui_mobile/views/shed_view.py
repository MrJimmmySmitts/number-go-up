"""The Garden Shed on the phone: what's picked out, the stands, and the Supplies bench.

The stands are the computer's drawing (:mod:`numbergoup.drawing.shed`) in the
upright layout, :data:`~numbergoup.drawing.shed.layout.TALL`, two to a row,
scrolling. Above them, the picked-out stand and what's in hand are said in words
that wrap; below, fixed, the bench is a grid of buttons. Tap a supply to pick it
up (tap it again to put it down), then tap pots to use it. With empty hands, a
tap looks at a pot, or harvests it once it's ripe. The shed grows in real time,
so the screen looks again every second while it's up.
"""

from __future__ import annotations

import asyncio
import contextlib
from typing import Any

import flet as ft
import flet.canvas as cv

from numbergoup.drawing.fit import Fit
from numbergoup.drawing.shed.draw import draw, tool_words
from numbergoup.drawing.shed.layout import TALL, TOOLS, Tool
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.shed.shed import HARVEST, Act, Shed
from numbergoup.palette import skill_colour
from numbergoup.ui_mobile.arcade.canvas import CanvasSketch
from numbergoup.ui_mobile.arcade.shapes import ShapeCache
from numbergoup.ui_mobile.views.help import help_button
from numbergoup.ui_mobile.views.host import ScreenHost
from numbergoup.wording.shed import (
    TAP_CONTROLS,
    TAP_HINT,
    harvest_text,
    harvested_text,
    holding_text,
    needs_text,
    pot_status,
    pot_title,
    stand_name,
)
from numbergoup.wording.taproom import GAME_ICONS

LOOK = 1.0  # seconds between looks at the shed
ACROSS = 3  # supplies to a row on the bench
START_WIDTH = 360.0  # the stands' width until the screen says (pixels)


class ShedScreen:
    """The Garden Shed, full screen; :meth:`start` keeps it looking, :meth:`stop` stops."""

    def __init__(self, host: ScreenHost) -> None:
        """Build the screen and look at the shed."""
        self.host = host
        self.shed: Shed | None = None
        self.selected: int | None = None
        self.held: Tool | None = None
        self._running = False
        colours = host.colours
        cabinet = Cabinet.SHED
        title = ft.Row(
            [
                ft.Text(
                    f"{GAME_ICONS[cabinet]} {cabinet.label}", size=20, weight=ft.FontWeight.W_700
                ),
                ft.Text(f"{cabinet.stat.label} game", color=skill_colour(cabinet.stat, colours)),
            ],
            vertical_alignment=ft.CrossAxisAlignment.END,
        )
        self.info = ft.Column(spacing=2)
        self.width = START_WIDTH
        self.canvas = cv.Canvas(height=self._height(), on_resize=self._resized)
        self._shapes = ShapeCache()
        self.stands = ft.GestureDetector(content=self.canvas, on_tap_up=self._tapped)
        self.bench = ft.Column(spacing=6)
        self.control = ft.Column(
            [
                title,
                self.info,
                ft.Column(
                    [self.stands],
                    scroll=ft.ScrollMode.AUTO,
                    expand=True,
                    horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                ),
                ft.Row(
                    [
                        ft.Text(
                            "Supplies", size=12, weight=ft.FontWeight.W_600, color=colours.muted
                        ),
                        help_button(host, f"How to play {cabinet.label}", TAP_CONTROLS),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
                self.bench,
            ],
            expand=True,
            spacing=8,
        )
        self.refresh()

    # ----- looking -----

    def start(self) -> None:
        """Look at the shed every second while the screen is up."""
        if not self._running:
            self._running = True
            self.host.page.run_task(self._run)

    @property
    def looking(self) -> bool:
        """Return whether it's looking at the shed every second (while it's up)."""
        return self._running

    def stop(self) -> None:
        """Stop looking (the screen is going, or the app went to the background)."""
        self._running = False

    async def _run(self) -> None:
        while self._running:
            await asyncio.sleep(LOOK)
            if self._running:
                self.refresh()

    def refresh(self) -> None:
        """Look at the shed and show it as it is now."""
        found: list[Shed] = []
        if self.host.attempt(lambda: found.append(self.host.companion.shed())):
            self.shed = found[0]
        self.redraw()

    def redraw(self) -> None:
        """Show the words, the stands and the bench."""
        shed = self.shed
        if shed is None:
            return
        self.info.controls = self._words(shed)
        fit = Fit.of(TALL.width, TALL.height, self.width, self._height(), 0.0)
        sketch = CanvasSketch(fit, self.host.colours)
        draw(sketch, shed, TALL, self.selected, self.held)
        shapes = self._shapes.shapes(sketch.marks)
        if shapes is not None:
            self.canvas.shapes = shapes
        self.canvas.height = self._height()
        self.bench.controls = self._bench(shed)
        with contextlib.suppress(RuntimeError):  # not on the page yet (it draws once it is)
            self.control.update()

    # ----- tending -----

    def pick_up(self, tool: Tool) -> None:
        """Pick up ``tool`` (or put it down if it's already in hand)."""
        holding = self.held is not None and self.held.key == tool.key
        self.held = None if holding else tool
        self.redraw()

    def use_on(self, index: int) -> None:
        """Use what's in hand on stand ``index``; with empty hands, look at it or harvest it."""
        self.selected = index
        shed = self.shed
        if self.held is not None:
            self._do(self.held.act(index))
        elif shed is not None and shed.pots[index].ripe:
            crop = shed.pots[index].crop
            if self._do(Act(HARVEST, index)) and crop is not None:
                self.host.toast(harvest_text(crop))
        self.refresh()

    def _do(self, act: Act) -> bool:
        return self.host.attempt(lambda: self.host.companion.tend(act))  # (a refusal is said)

    # ----- parts -----

    def _height(self) -> float:
        return self.width / TALL.width * TALL.height

    def _resized(self, event: cv.CanvasResizeEvent) -> None:
        width = float(event.width)
        if width > 0 and abs(width - self.width) > 0.5:
            self.width = width
            self.redraw()

    def _tapped(self, event: ft.TapEvent[Any]) -> None:
        position = event.local_position
        if position is None:
            return
        fit = Fit.of(TALL.width, TALL.height, self.width, self._height(), 0.0)
        spot = fit.to_game(position.x, position.y)
        index = TALL.stand_at(spot.x, spot.y)
        if index is not None:
            self.use_on(index)

    def _words(self, shed: Shed) -> list[ft.Control]:
        colours = self.host.colours
        lines: list[ft.Control] = []
        if self.selected is not None:
            pot = shed.pots[self.selected]
            lines.append(
                ft.Text(
                    f"{stand_name(self.selected)}: {pot_title(pot)}",
                    size=14,
                    weight=ft.FontWeight.W_700,
                )
            )
            lines.append(ft.Text(pot_status(pot, touch=True), size=13))
            needs = needs_text(pot)
            if needs:
                lines.append(ft.Text(needs, size=12, color=colours.muted))
        if self.held is not None:
            hand = ft.Text(
                holding_text(self.held.label, touch=True), size=12, color=colours.primary
            )
        else:
            hand = ft.Text(TAP_HINT, size=12, color=colours.muted)
        lines.append(hand)
        lines.append(ft.Text(harvested_text(shed), size=12, color=colours.muted))
        return lines

    def _bench(self, shed: Shed) -> list[ft.Control]:
        buttons = [self._supply(tool, shed) for tool in TOOLS]
        return [
            ft.Row(buttons[start : start + ACROSS], spacing=6)
            for start in range(0, len(buttons), ACROSS)
        ]

    def _supply(self, tool: Tool, shed: Shed) -> ft.Control:
        words = "\n".join(tool_words(tool, shed))
        holding = self.held is not None and self.held.key == tool.key
        kind = ft.FilledButton if holding else ft.OutlinedButton
        return kind(
            content=ft.Text(words, size=12, text_align=ft.TextAlign.CENTER),
            expand=True,
            on_click=lambda _e, chosen=tool: self.pick_up(chosen),
        )
