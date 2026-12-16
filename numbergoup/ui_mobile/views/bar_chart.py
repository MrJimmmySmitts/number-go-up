"""A bar chart of one of Records' charts on the phone: single, stacked or grouped bars.

As on the computer (:mod:`numbergoup.ui_qt.widgets.bar_chart`): round lines up the left,
a label under the bars (as many as fit) and a legend when there's more than one series.
The phone has no hover, so a tap on a bar lights it and writes what's in it under the
chart (:func:`numbergoup.wording.charts.bar_tip`); a second tap puts it out.

The bars are marks on a canvas made into shapes by a ``ShapeCache``, so lighting a bar
sends the phone one new shape, not the chart. The canvas is as wide as the list it's in:
it's drawn first for the page's width and again once it knows its own.
"""

from __future__ import annotations

import math

import flet as ft
import flet.canvas as cv
from sketchkit.fit import Fit
from sketchkit.flet.canvas import PIXELS_PER_POINT, CanvasSketch
from sketchkit.flet.shapes import ShapeCache
from sketchkit.palette import Palette
from sketchkit.sketch import XY

from numbergoup.design import (
    BODY_SMALL,
    CORNER_XS,
    LABEL_SMALL,
    SMALLEST_TEXT,
    SPACE_M,
    SPACE_S,
    SPACE_XS,
    roles,
)
from numbergoup.domain.charts import Chart, Shape, nice_top
from numbergoup.wording import charts as words
from numbergoup.wording.chart_colours import chart_colours

PLOT_HEIGHT = 160
"""The bars' area, in pixels, as on the computer; the labels under it add to it."""
BAR_SHARE = 0.7
"""How much of its slot a bar (or a group of bars) fills."""
LINE = SMALLEST_TEXT + SPACE_XS
"""A line of the smallest text, in pixels: the labels' row."""
LETTER = 0.6
"""A letter's width as a share of its size: a canvas can't measure text, so a fair guess."""
TEXT_POINTS = SMALLEST_TEXT / PIXELS_PER_POINT
HEIGHT = SPACE_S + PLOT_HEIGHT + SPACE_XS + LINE
"""The canvas's height: the bars and their labels."""


def text_width(text: str) -> float:
    """Return about how wide ``text`` is in the smallest text, in pixels."""
    return len(text) * SMALLEST_TEXT * LETTER


class Plot:
    """Where ``chart``'s bars go on a canvas ``width`` pixels wide (no toolkit)."""

    def __init__(self, chart: Chart, width: float) -> None:
        """Work out the axis's top, its numbers' room and each bucket's slot."""
        self.chart = chart
        if chart.shape is Shape.STACKED:
            highest = max((chart.total(i) for i in range(len(chart.buckets))), default=0)
        else:
            highest = max((v for s in chart.series for v in s.values), default=0)
        self.top, self.step = nice_top(highest)
        self.axis = [words.axis_text(chart, self.step * n) for n in range(self.lines)]
        self.left = max(text_width(text) for text in self.axis) + SPACE_S
        self.width = max(1.0, width - self.left - SPACE_XS)
        self.slot = self.width / max(1, len(chart.buckets))

    @property
    def lines(self) -> int:
        """How many round lines go up the left, 0 included."""
        return int(self.top / self.step) + 1

    @property
    def bottom(self) -> float:
        """The bars' foot, in pixels from the canvas's top."""
        return SPACE_S + PLOT_HEIGHT

    def height_of(self, value: float) -> float:
        """Return how tall a bar of ``value`` is, in pixels."""
        return PLOT_HEIGHT * value / self.top

    def bucket_at(self, x: float, y: float) -> int | None:
        """Return the bucket whose slot (or label) the point (``x``, ``y``) is on, or ``None``."""
        if not (self.left <= x < self.left + self.width and 0 <= y <= HEIGHT):
            return None
        index = int((x - self.left) / self.slot)
        return index if 0 <= index < len(self.chart.buckets) else None


class ChartCard:
    """One chart on the phone: its heading, the bars, a legend and what a tapped bar holds.

    :meth:`show` puts a fresh reading of the same chart in (another period, a sync),
    keeping the shapes that didn't change.
    """

    def __init__(self, chart: Chart, colours: Palette, width: float) -> None:
        """Make the card of ``chart``, drawn first for a canvas ``width`` pixels wide."""
        self.chart = chart
        self._palette = colours
        self._roles = roles(colours)
        self._width = width
        self.picked: int | None = None
        self._cache = ShapeCache()
        self.canvas = cv.Canvas(height=HEIGHT, on_resize=self._resized)
        self.tip = ft.Text(size=BODY_SMALL.size, color=self._roles.muted)
        self.legend = ft.Row(wrap=True, spacing=SPACE_M, run_spacing=SPACE_XS)
        heading = ft.Container(
            ft.Text(
                words.TITLES[chart.key],
                size=LABEL_SMALL.size,
                weight=ft.FontWeight.W_700,
                color=self._roles.muted,
            ),
            tooltip=words.TIPS[chart.key],
            padding=ft.Padding.only(top=SPACE_S),
        )
        self.bars = ft.GestureDetector(self.canvas, on_tap_down=self._tapped)
        self.control = ft.Column(
            [heading, self.bars, self.legend, self.tip],
            spacing=SPACE_XS,
            # Stretched, as a column's children are otherwise only as wide as they ask: a
            # canvas with no width of its own would be none (Flutter's CustomPaint).
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )
        self.show(chart)

    def show(self, chart: Chart) -> None:
        """Draw ``chart`` (a fresh reading of this one), keeping a tapped bar lit if it's there."""
        if self.picked is not None and self.picked >= len(chart.buckets):
            self.picked = None
        keys = [series.key for series in self.chart.series]
        self.chart = chart
        if not self.legend.controls or keys != [series.key for series in chart.series]:
            self.legend.controls = self._legend()
        self._draw()

    def tap(self, x: float, y: float) -> None:
        """Light the bar at (``x``, ``y``) and say what's in it; tapped again, put it out."""
        index = Plot(self.chart, self._width).bucket_at(x, y)
        self.picked = None if index == self.picked else index
        self._draw()
        self.control.update()

    def _tapped(self, event: ft.TapEvent[ft.GestureDetector]) -> None:
        if event.local_position is not None:
            self.tap(event.local_position.x, event.local_position.y)

    def _resized(self, event: cv.CanvasResizeEvent) -> None:
        """Draw again for the canvas's own width, once it's known (or it turns)."""
        if event.width and abs(event.width - self._width) >= 1:
            self._width = event.width
            self._draw()
            self.control.update()

    def _legend(self) -> list[ft.Control]:
        """A coloured square and a name for each series (none for a single one)."""
        if len(self.chart.series) <= 1:  # (one series needs no legend)
            return []
        colours = chart_colours(self.chart, self._palette)
        return [
            ft.Row(
                [
                    ft.Container(
                        width=SPACE_S,
                        height=SPACE_S,
                        bgcolor=colours.get(series.key, self._roles.accent),
                        border_radius=CORNER_XS,
                    ),
                    ft.Text(
                        words.legend_name(self.chart, series.key),
                        size=LABEL_SMALL.size,
                        color=self._roles.text,
                    ),
                ],
                spacing=SPACE_XS,
                tight=True,
            )
            for series in self.chart.series
        ]

    def _draw(self) -> None:
        """Draw the chart into the canvas, and say what's tapped (or what the chart is)."""
        plot = Plot(self.chart, self._width)
        sketch = CanvasSketch(Fit(1.0, 0.0, 0.0), self._palette)
        if self.picked is not None:
            sketch.box(
                plot.left + plot.slot * self.picked,
                SPACE_S,
                plot.slot,
                PLOT_HEIGHT,
                fill=self._roles.hover,
                radius=CORNER_XS,
            )
        self._lines(sketch, plot)
        self._bars(sketch, plot)
        self._labels(sketch, plot)
        shapes = self._cache.shapes(sketch.marks)
        if shapes is not None:
            self.canvas.shapes = shapes
        if self.picked is not None:
            self.tip.value = words.bar_tip(self.chart, self.picked)
        elif self.chart.empty:
            self.tip.value = words.EMPTY[self.chart.key]
        else:
            self.tip.value = words.TIPS[self.chart.key]

    def _lines(self, sketch: CanvasSketch, plot: Plot) -> None:
        for n, text in enumerate(plot.axis):
            y = plot.bottom - plot.height_of(plot.step * n)
            right = plot.left + plot.width
            sketch.line(XY(plot.left, y), XY(right, y), colour=self._roles.border, width=1.0)
            sketch.text(
                plot.left - SPACE_XS - text_width(text) / 2,
                y,
                text,
                colour=self._roles.muted,
                points=TEXT_POINTS,
            )

    def _bars(self, sketch: CanvasSketch, plot: Plot) -> None:
        chart = self.chart
        colours = chart_colours(chart, self._palette)
        width = plot.slot * BAR_SHARE
        for index in range(len(chart.buckets)):
            left = plot.left + plot.slot * index + (plot.slot - width) / 2
            base = plot.bottom
            for number, series in enumerate(chart.series):
                height = plot.height_of(series.values[index])
                if not height:
                    continue
                fill = colours.get(series.key, self._roles.accent)
                if chart.shape is Shape.GROUPED:
                    each = width / len(chart.series)
                    sketch.box(left + each * number, base - height, each, height, fill=fill)
                else:
                    sketch.box(left, base - height, width, height, fill=fill)
                    if chart.shape is Shape.STACKED:
                        base -= height

    def _labels(self, sketch: CanvasSketch, plot: Plot) -> None:
        """Each bar's label, skipping some so none overlap, always keeping the last."""
        labels = [words.bucket_label(bucket) for bucket in self.chart.buckets]
        widest = max((text_width(text) for text in labels), default=0) + SPACE_XS
        every = max(1, math.ceil(widest / plot.slot))
        last = len(labels) - 1
        y = plot.bottom + SPACE_XS + LINE / 2
        for index, text in enumerate(labels):
            if not (last - index) % every:
                middle = plot.left + plot.slot * (index + 0.5)
                sketch.text(middle, y, text, colour=self._roles.muted, points=TEXT_POINTS)
