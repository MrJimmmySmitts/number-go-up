"""A bar chart of one of Records' charts: single, stacked or grouped bars, painted.

Round lines up the left, a label under the bars (as many as fit), a legend under that
when there's more than one series, and a tooltip on every bar saying what's in it.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QHelpEvent,
    QMouseEvent,
    QPainter,
    QPaintEvent,
)
from PySide6.QtWidgets import QSizePolicy, QToolTip, QWidget

from numbergoup.design import CORNER_XS, SMALLEST_TEXT, SPACE_L, SPACE_S, SPACE_XS, roles
from numbergoup.domain.charts import Chart, Shape, nice_top
from numbergoup.wording import charts as words

if TYPE_CHECKING:
    from numbergoup.palette import Palette

PLOT_HEIGHT = 160
"""The bars' area, in pixels; the labels and legend add to it."""
BAR_SHARE = 0.7
"""How much of its slot a bar (or a group of bars) fills."""


class BarChartView(QWidget):
    """Draws a :class:`~numbergoup.domain.charts.Chart` in ``colours`` (a colour per series)."""

    def __init__(
        self,
        chart: Chart,
        colours: dict[str, str],
        palette: Palette,
        parent: QWidget | None = None,
    ) -> None:
        """Make the view of ``chart``."""
        super().__init__(parent)
        self.chart = chart
        self._colours = colours
        self._roles = roles(palette)
        self._hovered: int | None = None
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(self.sizeHint().height())

    def _small(self) -> QFont:
        font = QFont(self.font())
        font.setPixelSize(SMALLEST_TEXT)
        return font

    def _legend(self) -> bool:
        return len(self.chart.series) > 1

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt's name
        """As wide as there's room for; the bars, their labels and the legend high."""
        line = QFontMetrics(self._small()).height()
        legend = line + SPACE_S if self._legend() else 0
        return QSize(480, SPACE_S + PLOT_HEIGHT + SPACE_XS + line + legend)

    # ----- geometry -----

    def _top(self) -> tuple[float, float]:
        chart = self.chart
        if chart.shape is Shape.STACKED:
            highest = max((chart.total(i) for i in range(len(chart.buckets))), default=0)
        else:
            highest = max((v for s in chart.series for v in s.values), default=0)
        return nice_top(highest)

    def _plot(self) -> QRectF:
        """The bars' area: right of the axis numbers, above the labels."""
        metrics = QFontMetrics(self._small())
        top, step = self._top()
        widest = max(
            metrics.horizontalAdvance(words.axis_text(self.chart, step * n))
            for n in range(int(top / step) + 1)
        )
        left = widest + SPACE_S
        return QRectF(left, SPACE_S, max(1.0, self.width() - left - SPACE_XS), PLOT_HEIGHT)

    def _slot(self, plot: QRectF) -> float:
        return plot.width() / max(1, len(self.chart.buckets))

    def bucket_at(self, point: QPointF) -> int | None:
        """Return the bucket whose slot ``point`` is over, or ``None``."""
        plot = self._plot()
        if not plot.adjusted(0, 0, 0, SPACE_L).contains(point):
            return None
        index = int((point.x() - plot.left()) / self._slot(plot))
        return index if 0 <= index < len(self.chart.buckets) else None

    # ----- events -----

    def event(self, event: QEvent) -> bool:
        """Show a bar's tooltip over it, and none anywhere else."""
        if event.type() == QEvent.Type.ToolTip and isinstance(event, QHelpEvent):
            index = self.bucket_at(QPointF(event.pos()))
            if index is None:
                QToolTip.hideText()
            else:
                QToolTip.showText(event.globalPos(), words.bar_tip(self.chart, index), self)
            return True
        return super().event(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Light the slot under the pointer."""
        index = self.bucket_at(event.position())
        if index != self._hovered:
            self._hovered = index
            self.update()

    def leaveEvent(self, _event: QEvent) -> None:  # noqa: N802 - Qt's name
        """Put the light out."""
        self._hovered = None
        self.update()

    # ----- painting -----

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        """Draw the lines, the bars, the labels and the legend."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setFont(self._small())
        plot = self._plot()
        if self.chart.empty:
            self._lines(painter, plot)
            painter.setPen(QColor(self._roles.muted))
            painter.drawText(plot, Qt.AlignmentFlag.AlignCenter, words.EMPTY[self.chart.key])
        else:
            self._lines(painter, plot)
            self._bars(painter, plot)
        self._labels(painter, plot)
        if self._legend():
            self._draw_legend(painter, plot)
        painter.end()

    def _lines(self, painter: QPainter, plot: QRectF) -> None:
        top, step = self._top()
        metrics = painter.fontMetrics()
        for n in range(int(top / step) + 1):
            y = plot.bottom() - plot.height() * (step * n) / top
            painter.setPen(QColor(self._roles.border))
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            painter.setPen(QColor(self._roles.muted))
            text = words.axis_text(self.chart, step * n)
            painter.drawText(
                QRectF(0, y - metrics.height() / 2, plot.left() - SPACE_XS, metrics.height()),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                text,
            )

    def _bars(self, painter: QPainter, plot: QRectF) -> None:
        chart, (top, _step) = self.chart, self._top()
        slot = self._slot(plot)
        width = slot * BAR_SHARE
        painter.setPen(Qt.PenStyle.NoPen)
        for index in range(len(chart.buckets)):
            left = plot.left() + slot * index + (slot - width) / 2
            if index == self._hovered:
                painter.setBrush(QColor(self._roles.hover))
                painter.drawRoundedRect(
                    QRectF(plot.left() + slot * index, plot.top(), slot, plot.height()),
                    CORNER_XS,
                    CORNER_XS,
                )
            base = plot.bottom()
            for number, series in enumerate(chart.series):
                height = plot.height() * series.values[index] / top
                if not height:
                    continue
                painter.setBrush(QColor(self._colours.get(series.key, self._roles.accent)))
                if chart.shape is Shape.GROUPED:
                    each = width / len(chart.series)
                    painter.drawRect(QRectF(left + each * number, base - height, each, height))
                else:
                    painter.drawRect(QRectF(left, base - height, width, height))
                    if chart.shape is Shape.STACKED:
                        base -= height

    def _labels(self, painter: QPainter, plot: QRectF) -> None:
        """Each bar's label, skipping some so none overlap, always keeping the last."""
        chart, metrics = self.chart, painter.fontMetrics()
        slot = self._slot(plot)
        labels = [words.bucket_label(bucket) for bucket in chart.buckets]
        widest = max((metrics.horizontalAdvance(text) for text in labels), default=0) + SPACE_XS
        every = max(1, math.ceil(widest / slot))
        last = len(labels) - 1
        painter.setPen(QColor(self._roles.muted))
        for index, text in enumerate(labels):
            if (last - index) % every:
                continue
            middle = plot.left() + slot * (index + 0.5)
            painter.drawText(
                QRectF(middle - widest / 2, plot.bottom() + SPACE_XS, widest, metrics.height()),
                Qt.AlignmentFlag.AlignCenter,
                text,
            )

    def _draw_legend(self, painter: QPainter, plot: QRectF) -> None:
        metrics = painter.fontMetrics()
        y = plot.bottom() + SPACE_XS + metrics.height() + SPACE_S
        x = plot.left()
        box = metrics.height() - SPACE_XS
        for series in self.chart.series:
            name = words.legend_name(self.chart, series.key)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(self._colours.get(series.key, self._roles.accent)))
            painter.drawRoundedRect(
                QRectF(x, y + (metrics.height() - box) / 2, box, box), CORNER_XS / 2, CORNER_XS / 2
            )
            painter.setPen(QColor(self._roles.text))
            painter.drawText(QPointF(x + box + SPACE_XS, y + metrics.ascent()), name)
            x += box + SPACE_XS + metrics.horizontalAdvance(name) + SPACE_L
