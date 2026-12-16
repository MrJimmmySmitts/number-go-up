"""The colours of Records' charts, shared by both UIs (no toolkit).

Each series has its own: the stats' and rarities' colours, income green and spending red,
a tone for each goal, and the theme's accents for the single charts.
"""

from __future__ import annotations

from itertools import cycle

from sketchkit.palette import Palette

from numbergoup.design import roles
from numbergoup.domain.charts import Chart
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.palette import rarity_colour, stat_colour
from numbergoup.service.charts import INCOME, MONEY, RARITY, SAVED, SPENDING, STATS, WORDS, XP


def chart_colours(chart: Chart, palette: Palette) -> dict[str, str]:
    """Return a colour for each of ``chart``'s series: the stats' and rarities' own, and so on."""
    colours = roles(palette)
    if chart.key == STATS:
        return {skill.value: stat_colour(skill, palette) for skill in Skill}
    if chart.key == RARITY:
        return {rarity.value: rarity_colour(rarity, palette) for rarity in Rarity}
    if chart.key == MONEY:
        return {INCOME: colours.success, SPENDING: colours.danger}
    if chart.key == SAVED:
        tones = cycle(
            (
                colours.accent,
                colours.success,
                colours.special,
                colours.warning,
                rarity_colour(Rarity.RARE, palette),
                colours.muted,
            )
        )
        return {series.key: next(tones) for series in chart.series}
    single = {XP: colours.success, WORDS: colours.special}
    return {series.key: single.get(chart.key, colours.accent) for series in chart.series}
