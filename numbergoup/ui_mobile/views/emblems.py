"""The stats' emblems on the phone: a small Flet canvas for a task or a stat."""

from __future__ import annotations

import flet as ft
import flet.canvas as cv
from sketchkit.fit import Fit
from sketchkit.flet.canvas import CanvasSketch
from sketchkit.flet.shapes import make_all
from sketchkit.palette import Palette, mix

from numbergoup.design import CORNER_M, SPACE_S, SPACE_XS
from numbergoup.domain.progress import Progress
from numbergoup.domain.skills import Skill
from numbergoup.emblems import draw_emblems
from numbergoup.palette import stat_colour


def emblem_canvas(
    skills: tuple[Skill, ...],
    colours: Palette,
    *,
    width: float,
    height: float,
    faded: bool = False,
) -> cv.Canvas:
    """Return a canvas ``width`` by ``height`` pixels showing ``skills``' emblems.

    Args:
        skills: The stats to show, side by side.
        colours: The theme.
        width: The canvas's width, in pixels.
        height: Its height.
        faded: Whether to draw them pale (a task already done).
    """
    sketch = CanvasSketch(Fit(1.0, 0.0, 0.0), colours)

    def colour(skill: Skill) -> str:
        return mix(colours.surface, stat_colour(skill, colours), 0.35 if faded else 0.9)

    draw_emblems(sketch, skills, width=width, height=height, colours=colour)
    return cv.Canvas(shapes=make_all(sketch.marks), width=width, height=height)


def stat_chips(stats: dict[Skill, Progress], colours: Palette) -> ft.Control:
    """Return the six stats' levels as small chips that wrap, each with its emblem."""
    chips: list[ft.Control] = []
    for skill in Skill:
        level = stats[skill].level
        chips.append(
            ft.Container(
                content=ft.Row(
                    [
                        emblem_canvas((skill,), colours, width=16, height=16),
                        ft.Text(
                            f"{skill.short} {level}",
                            size=12,
                            weight=ft.FontWeight.W_700,
                            color=stat_colour(skill, colours),
                        ),
                    ],
                    spacing=4,
                    tight=True,
                ),
                padding=ft.Padding.symmetric(horizontal=SPACE_S, vertical=SPACE_XS),
                border_radius=CORNER_M,
                bgcolor=colours.surface,
                tooltip=f"{skill.label}: {skill.blurb}",
            )
        )
    return ft.Row(chips, wrap=True, spacing=SPACE_S, run_spacing=SPACE_S)
