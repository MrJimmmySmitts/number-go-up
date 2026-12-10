"""The six stats' levels, for the character sheet (Qt)."""

from __future__ import annotations

from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QWidget
from sketchkit.palette import Palette

from numbergoup.domain.progress import Progress
from numbergoup.domain.skills import Skill
from numbergoup.palette import stat_colour
from numbergoup.ui_qt.widgets.emblem_view import EmblemView
from numbergoup.ui_qt.widgets.glide_bar import GlideBar

COLUMNS = 3


class StatLevels(QWidget):
    """Each stat's emblem, name, level and progress through it, in a small grid."""

    def __init__(self, palette: Palette, parent: QWidget | None = None) -> None:
        """Build the grid; call :meth:`show_levels` to fill it in."""
        super().__init__(parent)
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(4)
        self.labels: dict[Skill, QLabel] = {}
        self._bars: dict[Skill, GlideBar] = {}
        self._cells: dict[Skill, QWidget] = {}
        for index, skill in enumerate(Skill):
            cell = QWidget()
            row = QHBoxLayout(cell)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(6)
            emblem = EmblemView(palette, (skill,))
            emblem.setFixedSize(20, 20)
            emblem.setToolTip("")
            row.addWidget(emblem)
            label = QLabel()
            label.setStyleSheet(
                f"color: {stat_colour(skill, palette)}; font-size: 8pt; font-weight: 700;"
            )
            row.addWidget(label)
            bar = GlideBar(stat_colour(skill, palette), palette.border, width=44, height=4)
            bar.setFixedWidth(44)
            row.addWidget(bar)
            grid.addWidget(cell, index // COLUMNS, index % COLUMNS)
            self.labels[skill] = label
            self._bars[skill] = bar
            self._cells[skill] = cell

    def show_levels(self, levels: dict[Skill, Progress]) -> None:
        """Show each stat's level, and how far through it."""
        for skill in Skill:
            level = levels[skill]
            self.labels[skill].setText(f"{skill.short} {level.level}")
            self._bars[skill].set(level.fraction)
            self._cells[skill].setToolTip(
                f"{skill.label}, level {level.level}: {level.into} / {level.needed} XP"
                f"\nTrained by {skill.blurb}."
            )
