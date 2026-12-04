"""The Garden Shed drawn: stands, pots, gauges and the Supplies bench, in plain frames.

There's no art, on purpose: each stand is a frame with its pot (filled when it
has soil), a placeholder box for the plant (growing taller as it grows), gauges
for its water and three nutrients, and its weeds and bugs as words. Clicks are
passed on as a stand or a supply (right-click: put down what's in hand).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QMouseEvent, QPainter, QPaintEvent
from PySide6.QtWidgets import QSizePolicy, QWidget

from numbergoup.games.shed.crops import Nutrient
from numbergoup.games.shed.pot import Pot
from numbergoup.games.shed.shed import STATIONS, Shed
from numbergoup.ui_qt.arcade.sketch import Fit, Sketch
from numbergoup.ui_qt.shed.layout import (
    HEIGHT,
    INFO,
    TOOLS,
    WIDTH,
    Rect,
    Tool,
    bench,
    slot,
    stand,
    stand_at,
    tool_at,
)
from numbergoup.ui_qt.style import mix
from numbergoup.wording.shed import (
    HINT,
    harvested_text,
    holding_text,
    needs_text,
    pot_status,
    pot_title,
    stand_name,
)

if TYPE_CHECKING:
    from numbergoup.palette import Palette
    from numbergoup.ui_qt.host import Coloured

SMALL = 0.42  # text, in units
GAUGE = 0.26  # a gauge's height
LINE = 0.75  # between lines of the middle text
SOIL = 0.25  # the soil's strip at the top of a pot


class ShedView(QWidget):
    """The shed, drawn to fit."""

    stand_clicked = Signal(int, bool)
    """A stand was clicked: its index, and whether with the second button."""
    tool_clicked = Signal(str)
    """A supply on the bench was clicked: its key."""
    put_down = Signal()
    """The second button was clicked away from the stands: put down what's in hand."""

    def __init__(self, host: Coloured, parent: QWidget | None = None) -> None:
        """Make an empty shed; :meth:`show_shed` fills it."""
        super().__init__(parent)
        self.host = host
        self.shed: Shed | None = None
        self.selected: int | None = None
        self.held: Tool | None = None
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(480, 360)

    def show_shed(self, shed: Shed) -> None:
        """Draw ``shed``."""
        self.shed = shed
        self.update()

    def fit(self) -> Fit:
        """Return how the shed's units sit on the view."""
        return Fit.of(WIDTH, HEIGHT, self.width(), self.height())

    # ----- input -----

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Pass on a click on a stand or a supply."""
        self.setFocus()
        at = self.fit().to_game(event.position().x(), event.position().y())
        alt = event.button() == Qt.MouseButton.RightButton
        index = stand_at(at.x, at.y)
        tool = tool_at(at.x, at.y)
        if index is not None:
            self.stand_clicked.emit(index, alt)
        elif tool is not None and not alt:
            self.tool_clicked.emit(tool.key)
        elif alt:
            self.put_down.emit()

    # ----- drawing -----

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        """Draw the stands, the bench and the words in the middle."""
        del event
        if self.shed is None:
            return
        painter = QPainter(self)
        try:
            sketch = Sketch(painter, self.fit(), self.host.colours)
            sketch.frame(0, 0, WIDTH, HEIGHT)
            for index in range(STATIONS):
                self._stand(sketch, index, self.shed.pots[index])
            self._bench(sketch, self.shed)
            self._middle(sketch, self.shed)
        finally:
            painter.end()

    def _stand(self, sketch: Sketch, index: int, pot: Pot) -> None:
        colours = sketch.colours
        place = stand(index)
        chosen = index == self.selected
        line = colours.primary if chosen else colours.border
        sketch.box(place.left, place.top, place.width, place.height, line=line, radius=0.3)
        if chosen:
            inner = 0.08
            sketch.box(
                place.left + inner,
                place.top + inner,
                place.width - 2 * inner,
                place.height - 2 * inner,
                line=colours.primary,
                radius=0.25,
            )
        middle = place.left + place.width / 2
        size = sketch.points(SMALL)
        sketch.text(middle, place.top + 0.45, pot_title(pot), points=size, bold=True)
        if pot.soil:
            _gauges(sketch, place, pot)
        _plant(sketch, place, pot)
        _pot(sketch, place, pot)

    def _bench(self, sketch: Sketch, shed: Shed) -> None:
        colours = sketch.colours
        place = bench()
        sketch.box(
            place.left, place.top, place.width, place.height, line=colours.border, radius=0.3
        )
        size = sketch.points(SMALL)
        middle = place.left + place.width / 2
        sketch.text(
            middle, place.top + 0.5, "Supplies", colour=colours.muted, points=size, bold=True
        )
        for index, tool in enumerate(TOOLS):
            spot = slot(index)
            held = self.held is not None and tool.key == self.held.key
            fill = colours.primary_soft if held else None
            line = colours.primary if held else colours.border
            sketch.box(
                spot.left, spot.top, spot.width, spot.height, line=line, fill=fill, radius=0.2
            )
            words = tool.label.split(" ", 1)
            if tool.crop is not None:
                words = [tool.crop.label, f"seeds ×{shed.seeds[tool.crop]}"]
            centre = spot.left + spot.width / 2
            for row, word in enumerate(words):
                y = spot.top + spot.height / 2 + (row - (len(words) - 1) / 2) * LINE
                sketch.text(centre, y, word, points=size * 0.9)

    def _middle(self, sketch: Sketch, shed: Shed) -> None:
        colours = sketch.colours
        x, y = INFO
        size = sketch.points(SMALL * 1.15)
        lines: list[tuple[str, str, bool]] = []
        if self.selected is not None:
            pot = shed.pots[self.selected]
            title = f"{stand_name(self.selected)}: {pot_title(pot)}"
            lines += [(title, colours.text, True), (pot_status(pot), colours.text, False)]
            needs = needs_text(pot)
            if needs:
                lines.append((needs, colours.muted, False))
        held = holding_text(self.held.label) if self.held is not None else HINT
        lines.append(("", colours.text, False))
        lines.append((held, colours.primary if self.held else colours.muted, False))
        lines.append((harvested_text(shed), colours.muted, False))
        for row, (words, colour, bold) in enumerate(lines):
            sketch.text(x, y + row * LINE, words, colour=colour, points=size, bold=bold)


def nutrient_colour(nutrient: Nutrient | None, colours: Palette) -> str:
    """Return a gauge's colour: water (``None``) and each nutrient its own."""
    shades = {
        None: colours.primary,
        Nutrient.NITROGEN: colours.green,
        Nutrient.PHOSPHORUS: colours.purple,
        Nutrient.POTASSIUM: colours.amber,
    }
    return shades[nutrient]


def _gauges(sketch: Sketch, place: Rect, pot: Pot) -> None:
    colours = sketch.colours
    rows: list[tuple[str, float, Nutrient | None]] = [("W", pot.water, None)]
    rows += [(n.letter, pot.nutrients[n], n) for n in Nutrient]
    size = sketch.points(SMALL * 0.8)
    left = place.left + 0.75
    width = place.width - 1.05
    for row, (letter, level, nutrient) in enumerate(rows):
        y = place.top + 0.95 + row * (GAUGE + 0.12)
        sketch.text(place.left + 0.4, y + GAUGE / 2, letter, colour=colours.muted, points=size)
        sketch.box(left, y, width, GAUGE, fill=colours.track, radius=GAUGE / 2)
        if level > 0:
            colour = nutrient_colour(nutrient, colours)
            sketch.box(left, y, width * level, GAUGE, fill=colour, radius=GAUGE / 2)


def _plant(sketch: Sketch, place: Rect, pot: Pot) -> None:
    if pot.crop is None:
        return
    colours = sketch.colours
    room = 1.5  # the most height a plant takes
    bottom = place.top + place.height - 1.3  # just above the pot
    height = 0.3 + (room - 0.3) * pot.growth
    width = 1.8
    left = place.left + (place.width - width) / 2
    if pot.ripe:
        sketch.box(left, bottom - height, width, height, fill=colours.green, radius=0.2)
        sketch.text(left + width / 2, bottom - height / 2, "Ripe", colour=colours.on_primary,
                    points=sketch.points(SMALL * 0.9), bold=True)  # fmt: skip
    else:
        sketch.placeholder(left, bottom - height, width, height)


def _pot(sketch: Sketch, place: Rect, pot: Pot) -> None:
    colours = sketch.colours
    width, height = 3.2, 1.1
    left = place.left + (place.width - width) / 2
    top = place.top + place.height - height - 0.12
    sketch.box(left, top, width, height, line=colours.muted, radius=0.15)
    if pot.soil:  # a strip of soil along the top, leaving room for words below
        soil = mix(colours.amber, colours.surface, 0.4)
        sketch.box(left + 0.06, top + 0.06, width - 0.12, SOIL, fill=soil, radius=0.1)
    pests = [(name, level) for name, level in (("weeds", pot.weeds), ("bugs", pot.bugs)) if level]
    size = sketch.points(SMALL * 0.8)
    for row, (name, level) in enumerate(pests):
        y = top + SOIL + (height - SOIL) / 2 + (row - (len(pests) - 1) / 2) * 0.38
        words = f"{name} {level:.0%}"
        sketch.text(left + width / 2, y, words, colour=colours.red, points=size, bold=True)
