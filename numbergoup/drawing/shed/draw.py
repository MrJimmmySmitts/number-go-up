"""The Garden Shed drawn: stands, pots, gauges and the Supplies bench, in plain frames.

There's no art, on purpose: each stand is a frame with its pot (a strip of soil
once it's filled), a placeholder box for the plant (growing taller as it
grows, a green "Ripe" box when it's ready), gauges for its water and three
nutrients, and its weeds and bugs as words. A layout with a bench and words
(the computer's) gets those drawn too.
"""

from __future__ import annotations

from numbergoup.drawing.shed.layout import TOOLS, Rect, ShedLayout, Tool
from numbergoup.drawing.sketch import Sketch
from numbergoup.games.shed.crops import Nutrient
from numbergoup.games.shed.pot import Pot
from numbergoup.games.shed.shed import Shed
from numbergoup.palette import Palette, mix
from numbergoup.wording.shed import (
    HINT,
    harvested_text,
    holding_text,
    needs_text,
    pot_status,
    pot_title,
    stand_name,
)

SMALL = 0.42  # text, in units
GAUGE = 0.26  # a gauge's height
LINE = 0.75  # between lines of the middle text
SOIL = 0.25  # the soil's strip at the top of a pot


def draw(
    sketch: Sketch,
    shed: Shed,
    layout: ShedLayout,
    selected: int | None = None,
    held: Tool | None = None,
) -> None:
    """Draw ``shed`` in ``layout``: stand ``selected`` picked out, and ``held`` in hand."""
    sketch.frame(0, 0, layout.width, layout.height)
    for index, place in enumerate(layout.stands):
        _stand(sketch, place, shed.pots[index], chosen=index == selected)
    if layout.bench is not None:
        _bench(sketch, shed, layout, held)
    if layout.info is not None:
        _middle(sketch, shed, layout.info, selected, held)


def _stand(sketch: Sketch, place: Rect, pot: Pot, *, chosen: bool) -> None:
    colours = sketch.colours
    line = colours.primary if chosen else colours.border
    sketch.box(place.left, place.top, place.width, place.height, line=line, radius=0.3)
    if chosen:  # a doubled frame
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


def _bench(sketch: Sketch, shed: Shed, layout: ShedLayout, held: Tool | None) -> None:
    colours = sketch.colours
    place = layout.bench
    if place is None:
        return
    sketch.box(place.left, place.top, place.width, place.height, line=colours.border, radius=0.3)
    size = sketch.points(SMALL)
    middle = place.left + place.width / 2
    sketch.text(middle, place.top + 0.5, "Supplies", colour=colours.muted, points=size, bold=True)
    for tool, spot in zip(TOOLS, layout.slots, strict=True):
        holding = held is not None and tool.key == held.key
        fill = colours.primary_soft if holding else None
        line = colours.primary if holding else colours.border
        sketch.box(spot.left, spot.top, spot.width, spot.height, line=line, fill=fill, radius=0.2)
        words = tool_words(tool, shed)
        centre = spot.left + spot.width / 2
        for row, word in enumerate(words):
            y = spot.top + spot.height / 2 + (row - (len(words) - 1) / 2) * LINE
            sketch.text(centre, y, word, points=size * 0.9)


def tool_words(tool: Tool, shed: Shed) -> list[str]:
    """Return a supply's label in two short lines (seeds say how many are left)."""
    if tool.crop is not None:
        return [tool.crop.label, f"seeds ×{shed.seeds[tool.crop]}"]
    return tool.label.split(" ", 1)


def _middle(
    sketch: Sketch,
    shed: Shed,
    info: tuple[float, float],
    selected: int | None,
    held: Tool | None,
) -> None:
    colours = sketch.colours
    x, y = info
    size = sketch.points(SMALL * 1.15)
    lines: list[tuple[str, str, bool]] = []
    if selected is not None:
        pot = shed.pots[selected]
        title = f"{stand_name(selected)}: {pot_title(pot)}"
        lines += [(title, colours.text, True), (pot_status(pot), colours.text, False)]
        needs = needs_text(pot)
        if needs:
            lines.append((needs, colours.muted, False))
    hand = holding_text(held.label) if held is not None else HINT
    lines.append(("", colours.text, False))
    lines.append((hand, colours.primary if held else colours.muted, False))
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
