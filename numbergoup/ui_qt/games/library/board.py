"""The Library's board: a square of numbered blocks with one gap, to click into order."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout, QPushButton, QWidget

from numbergoup.games.library import GAP, Puzzle, solved_board
from numbergoup.ui_qt.games.library.look import TILE_SIZES
from numbergoup.ui_qt.style import set_kind


class SlideBoard(QWidget):
    """The blocks of a :class:`~numbergoup.games.library.Puzzle`; clicking one asks to slide it."""

    picked = Signal(int)  # the index of the block clicked

    def __init__(self, parent: QWidget | None = None) -> None:
        """Start empty; :meth:`show_puzzle` fills it."""
        super().__init__(parent)
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setSpacing(6)
        self.tiles: list[QPushButton] = []
        self._size = 0

    def show_puzzle(self, puzzle: Puzzle | None) -> None:
        """Show ``puzzle``'s blocks as they are now (``None`` shows nothing)."""
        size = puzzle.size if puzzle is not None else 0
        if size != self._size:
            self._lay_out(size)
        if puzzle is None:
            return
        goal = solved_board(size)
        for index, (button, tile) in enumerate(zip(self.tiles, puzzle.tiles, strict=True)):
            button.setText("" if tile == GAP else str(tile))
            button.setEnabled(puzzle.can_slide(index))
            set_kind(button, gap=tile == GAP, home=tile == goal[index] != GAP)

    def _lay_out(self, size: int) -> None:
        """Make a fresh ``size`` by ``size`` square of blocks."""
        for button in self.tiles:
            self._grid.removeWidget(button)
            button.deleteLater()
        self.tiles = []
        self._size = size
        side = TILE_SIZES.get(size, 56)
        for index in range(size * size):
            button = QPushButton("")
            button.setObjectName("slideTile")
            button.setFixedSize(side, side)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # arrow keys go to the page
            button.clicked.connect(lambda _checked=False, index=index: self.picked.emit(index))
            self._grid.addWidget(button, *divmod(index, size))
            self.tiles.append(button)
