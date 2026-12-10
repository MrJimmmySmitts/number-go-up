"""The six stats' levels, for the character sheet (Qt)."""

from __future__ import annotations

from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget
from sketchkit.palette import Palette

from numbergoup.design import LABEL_MEDIUM, SPACE_M, SPACE_S, SPACE_XL, SPACE_XS
from numbergoup.domain.progress import Progress
from numbergoup.domain.skills import Skill
from numbergoup.palette import stat_colour
from numbergoup.ui_qt.widgets.emblem_view import EmblemView
from numbergoup.ui_qt.widgets.glide_bar import GlideBar

COLUMNS = 3
EMBLEM = 24
"""Each stat's emblem, square."""
BAR = 96
"""Each stat's progress bar's width."""


class StatLevels(QWidget):
    """Each stat's emblem, name, level and progress through it, in a 3 by 2 grid."""

    def __init__(self, palette: Palette, parent: QWidget | None = None) -> None:
        """Build the grid; call :meth:`show_levels` to fill it in."""
        super().__init__(parent)
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(SPACE_XL)
        grid.setVerticalSpacing(SPACE_M)
        self.labels: dict[Skill, QLabel] = {}
        self.levels: dict[Skill, QLabel] = {}
        self._bars: dict[Skill, GlideBar] = {}
        self._cells: dict[Skill, QWidget] = {}
        for index, skill in enumerate(Skill):
            colour = stat_colour(skill, palette)
            cell = QWidget()
            row = QHBoxLayout(cell)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(SPACE_S)
            emblem = EmblemView(palette, (skill,))
            emblem.setFixedSize(EMBLEM, EMBLEM)
            emblem.setToolTip("")
            row.addWidget(emblem)
            holder = QWidget()
            holder.setFixedWidth(BAR)  # the level sits at the end of its bar
            words = QVBoxLayout(holder)
            words.setContentsMargins(0, 0, 0, 0)
            words.setSpacing(SPACE_XS)
            line = QHBoxLayout()
            line.setSpacing(SPACE_S)
            label = QLabel(skill.label)
            label.setStyleSheet(
                f"color: {colour}; font-size: {LABEL_MEDIUM.size}px; font-weight: 700;"
            )
            line.addWidget(label)
            line.addStretch(1)
            level = QLabel()
            level.setStyleSheet(f"font-size: {LABEL_MEDIUM.size}px; font-weight: 700;")
            line.addWidget(level)
            words.addLayout(line)
            bar = GlideBar(colour, palette.border, width=BAR, height=4)
            bar.setFixedWidth(BAR)
            words.addWidget(bar)
            row.addWidget(holder)
            row.addStretch(1)
            grid.addWidget(cell, index // COLUMNS, index % COLUMNS)
            self.labels[skill] = label
            self.levels[skill] = level
            self._bars[skill] = bar
            self._cells[skill] = cell

    def show_levels(self, levels: dict[Skill, Progress]) -> None:
        """Show each stat's level, and how far through it."""
        for skill in Skill:
            level = levels[skill]
            self.levels[skill].setText(f"Lv {level.level}")
            self._bars[skill].set(level.fraction)
            self._cells[skill].setToolTip(
                f"{skill.label}, level {level.level}: {level.into} / {level.needed} XP"
                f"\nTrained by {skill.blurb}."
            )
