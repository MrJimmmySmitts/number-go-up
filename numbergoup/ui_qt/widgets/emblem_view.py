"""A task's stat emblems, drawn as big as fit its space (Qt)."""

from __future__ import annotations

from PySide6.QtGui import QPainter, QPaintEvent
from PySide6.QtWidgets import QSizePolicy, QWidget
from sketchkit.fit import Fit
from sketchkit.palette import Palette, mix
from sketchkit.qt.sketch import QtSketch

from numbergoup.domain.skills import Skill
from numbergoup.emblems import draw_emblems
from numbergoup.palette import stat_colour
from numbergoup.ui_qt.widgets.tip import tip

LARGEST = 64  # pixels: the emblems never grow past this, however much room there is


class EmblemView(QWidget):
    """Draws a task's stats' emblems side by side, centred, in their colours."""

    def __init__(
        self,
        palette: Palette,
        skills: tuple[Skill, ...],
        *,
        faded: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        """Show ``skills``; ``faded`` draws them pale, for a task done or not yet due."""
        super().__init__(parent)
        self.skills = skills
        self._palette = palette
        self._faded = faded
        self.setMinimumHeight(28)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        names = ", ".join(skill.label for skill in skills)
        self.setToolTip(
            tip(palette, f"Trains {names}", "Its XP is shared between them.")
            if len(skills) > 1
            else tip(palette, f"Trains {names}", "Its XP all goes to it.")
            if skills
            else ""
        )

    def colour(self, skill: Skill) -> str:
        """Return the colour ``skill``'s emblem is drawn in."""
        own = stat_colour(skill, self._palette)
        return mix(self._palette.surface, own, 0.35 if self._faded else 0.85)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        """Draw the emblems."""
        del event
        height = min(self.height(), LARGEST)
        painter = QPainter(self)
        try:
            sketch = QtSketch(painter, Fit(1.0, 0.0, (self.height() - height) / 2), self._palette)
            draw_emblems(
                sketch, self.skills, width=self.width(), height=height, colours=self.colour
            )
        finally:
            painter.end()
