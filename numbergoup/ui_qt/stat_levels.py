"""The six stats' levels, for the character sheet (Qt)."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)
from sketchkit.palette import Palette

from numbergoup.design import LABEL_LARGE, SPACE_L, SPACE_S, SPACE_XL, SPACE_XS
from numbergoup.domain.progress import Progress
from numbergoup.domain.skills import Skill
from numbergoup.palette import stat_colour
from numbergoup.ui_qt.widgets.emblem_view import EmblemView
from numbergoup.ui_qt.widgets.glide_bar import GlideBar
from numbergoup.ui_qt.widgets.tip import tip

COLUMNS = 3
EMBLEM = 24
"""Each stat's emblem, square (:data:`EMBLEM_ROOMY` when there's room to spare)."""
EMBLEM_ROOMY = 28
BAR = 96
"""Each stat's progress bar's smallest width; it widens with the panel up to :data:`BAR_MOST`."""
BAR_MOST = 240
"""Each stat's progress bar's largest width."""


class StatLevels(QWidget):
    """Each stat's emblem, name, level and progress through it, in a 3 by 2 grid."""

    def __init__(self, palette: Palette, parent: QWidget | None = None) -> None:
        """Build the grid; call :meth:`show_levels` to fill it in."""
        super().__init__(parent)
        self._palette = palette
        grid = self._grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(SPACE_XL)
        grid.setVerticalSpacing(SPACE_S)
        for column in range(COLUMNS):
            grid.setColumnStretch(column, 1)  # the three columns share the width evenly
        self.labels: dict[Skill, QLabel] = {}
        self.levels: dict[Skill, QLabel] = {}
        self._bars: dict[Skill, GlideBar] = {}
        self._cells: dict[Skill, QWidget] = {}
        self._emblems: list[EmblemView] = []
        for index, skill in enumerate(Skill):
            colour = stat_colour(skill, palette)
            cell = QWidget()
            row = QHBoxLayout(cell)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(SPACE_S)
            emblem = EmblemView(palette, (skill,))
            emblem.setFixedSize(EMBLEM, EMBLEM)
            emblem.setToolTip("")
            self._emblems.append(emblem)
            row.addWidget(emblem)
            holder = QWidget()  # the level sits at the end of its bar, which widens
            holder.setMinimumWidth(BAR)
            holder.setMaximumWidth(BAR_MOST)
            holder.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            words = QVBoxLayout(holder)
            words.setContentsMargins(0, 0, 0, 0)
            words.setSpacing(SPACE_XS)
            line = QHBoxLayout()
            line.setSpacing(SPACE_S)
            label = QLabel(skill.label)
            label.setStyleSheet(
                f"color: {colour}; font-size: {LABEL_LARGE.size}px; font-weight: 700;"
            )
            line.addWidget(label)
            line.addStretch(1)
            level = QLabel()
            level.setStyleSheet(f"font-size: {LABEL_LARGE.size}px; font-weight: 700;")
            line.addWidget(level)
            words.addLayout(line)
            bar = GlideBar(colour, palette.border, width=BAR, height=6)
            words.addWidget(bar)
            row.addWidget(holder, 1)
            grid.addWidget(cell, index // COLUMNS, index % COLUMNS)
            self.labels[skill] = label
            self.levels[skill] = level
            self._bars[skill] = bar
            self._cells[skill] = cell

    def set_roomy(self, roomy: bool) -> None:
        """Space the stats out, with bigger emblems, when the panel has room to spare."""
        self._grid.setVerticalSpacing(SPACE_L if roomy else SPACE_S)
        size = EMBLEM_ROOMY if roomy else EMBLEM
        for emblem in self._emblems:
            emblem.setFixedSize(size, size)

    def show_levels(self, levels: dict[Skill, Progress]) -> None:
        """Show each stat's level, and how far through it."""
        for skill in Skill:
            level = levels[skill]
            self.levels[skill].setText(f"Lv {level.level}")
            self._bars[skill].set(level.fraction)
            self._cells[skill].setToolTip(
                tip(
                    self._palette,
                    f"{skill.label} · level {level.level}",
                    f"{level.into:,} / {level.needed:,} XP:"
                    f" {level.needed - level.into:,} more to level {level.level + 1}.",
                    f"Trained by {skill.blurb}.",
                )
            )
