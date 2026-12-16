"""The records window's building blocks (Qt): labels, a grid of tiles, streak and game rows."""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QVBoxLayout

from numbergoup.design import CORNER_M, SPACE_M, SPACE_S, SPACE_XS
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.tasks import Task
from numbergoup.palette import Palette, rarity_colour
from numbergoup.shelf.records import GameRecords
from numbergoup.wording.records import Tile, streak_text


def label(text: str, name: str = "", style: str = "") -> QLabel:
    """Return a label with an object name (for the stylesheet) or its own style."""
    widget = QLabel(text)
    if name:
        widget.setObjectName(name)
    if style:
        widget.setStyleSheet(style)
    return widget


def tile_grid(tiles: Sequence[Tile], palette: Palette) -> QGridLayout:
    """Return ``tiles`` in a grid two wide, each a figure with its title, unit and detail."""
    grid = QGridLayout()
    grid.setSpacing(SPACE_S)
    for index, tile in enumerate(tiles):
        frame = QFrame()
        frame.setObjectName("tile")
        frame.setStyleSheet(
            f"QFrame#tile {{ background: {palette.field}; border: 1px solid {palette.border};"
            f" border-radius: {CORNER_M}px; }}"
        )
        box = QVBoxLayout(frame)
        box.setContentsMargins(SPACE_M, SPACE_S, SPACE_M, SPACE_S)
        box.setSpacing(0)
        box.addWidget(label(tile.title, "tiny"))
        line = QHBoxLayout()
        line.setSpacing(SPACE_XS)
        line.addWidget(label(tile.value, "appTitle"))
        line.addWidget(label(tile.unit, "small"), alignment=Qt.AlignmentFlag.AlignBottom)
        line.addStretch(1)
        box.addLayout(line)
        box.addWidget(label(tile.detail, "small"))
        grid.addWidget(frame, index // 2, index % 2)
    return grid


def streak_row(task: Task, longest: int, current: int, unit: str, palette: Palette) -> QHBoxLayout:
    """Return a task's streak: its title in its rarity's colour, then now and its best."""
    row = QHBoxLayout()
    tone = rarity_colour(task.rarity, palette)
    colour = palette.text if task.rarity is Rarity.COMMON else tone
    row.addWidget(label(task.title, style=f"color: {colour}; font-weight: 600;"), 1)
    row.addWidget(label(streak_text(longest, current, unit), "strong"))
    return row


def game_rows(game: GameRecords, palette: Palette) -> list[QHBoxLayout]:
    """Return a game's records: its name and tally, then each variant's best and its day."""
    head = QHBoxLayout()
    head.addWidget(
        label(f"{game.icon} {game.name}", style=f"color: {palette.text}; font-weight: 600;"), 1
    )
    head.addWidget(label(game.tally, "small"))
    rows = [head]
    for best in game.bests:
        row = QHBoxLayout()
        row.setContentsMargins(SPACE_M, 0, 0, 0)
        row.addWidget(label(best.variant or "Best", "small"), 1)
        row.addWidget(label(best.value, "strong"))
        row.addWidget(label(best.when, "small"))
        rows.append(row)
    return rows


def line_row(left: str, right: str) -> QHBoxLayout:
    """Return a plain line: words on the left, a small note on the right."""
    row = QHBoxLayout()
    row.addWidget(label(left, "strong"), 1)
    row.addWidget(label(right, "small"))
    return row
