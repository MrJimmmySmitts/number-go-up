"""Minesweeper, Wits' game: the classic (no toolkit).

A field of covered squares hides some mines. Click a square to uncover it: a
mine ends the game; otherwise it shows how many of its eight neighbours are
mines, and a square with none opens all its neighbours too, spreading across
the empty patch. Flag the squares you're sure hide mines (the second button).
Uncover every square that isn't a mine to win, against the clock.

As in the original:

* **The first square is never a mine.** The mines are laid only after the
  first click, around it; the clock starts then too (flagging doesn't start it).
* **Chording.** Clicking an uncovered number whose flags are all placed (as
  many flagged neighbours as its number) uncovers the rest of its neighbours
  at once. If a flag was wrong, that sets a mine off.
* **Three difficulties** (:class:`Level`): Beginner, Intermediate and Expert.
* Winning flags every mine; losing shows them all, and marks wrong flags.

The score kept is the number of safe squares uncovered; the record is the
fastest win at each difficulty.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Iterator
from enum import Enum

from numbergoup.games.arcade.core import ArcadeGame

Cell = tuple[int, int]


class Level(Enum):
    """A difficulty: (key, name, columns, rows, mines)."""

    BEGINNER = ("beginner", "Beginner", 9, 9, 10)
    INTERMEDIATE = ("intermediate", "Intermediate", 16, 16, 40)
    EXPERT = ("expert", "Expert", 30, 16, 99)

    def __init__(self, key: str, label: str, columns: int, rows: int, mines: int) -> None:
        """Unpack the member's value into named attributes."""
        self.key = key
        self.label = label
        self.columns = columns
        self.rows = rows
        self.mines = mines

    @classmethod
    def from_key(cls, key: object) -> Level:
        """Return the level stored as ``key`` (Beginner if there's none)."""
        return next((level for level in cls if level.key == key), cls.BEGINNER)


class Mines(ArcadeGame):
    """One game of Minesweeper at a :class:`Level`."""

    def __init__(self, seed: int, level: Level = Level.BEGINNER) -> None:
        """Start a covered field (its mines are laid on the first click)."""
        super().__init__(seed)
        self.level = level
        self.width = float(level.columns)
        self.height = float(level.rows)
        self.mines: frozenset[Cell] = frozenset()
        self.uncovered: set[Cell] = set()
        self.flags: set[Cell] = set()
        self.blown: Cell | None = None  # the mine that went off
        self._counts: tuple[frozenset[Cell], dict[Cell, int]] = (self.mines, {})

    # ----- what the UI reads -----

    @property
    def laid(self) -> bool:
        """Return whether the mines have been laid (after the first click)."""
        return bool(self.mines)

    @property
    def mine_count(self) -> int:
        """Return how many mines there are (or will be, once laid)."""
        return len(self.mines) if self.laid else self.level.mines

    @property
    def mines_left(self) -> int:
        """Return the mines less the flags placed (below zero if there are too many flags)."""
        return self.mine_count - len(self.flags)

    @property
    def safe_cells(self) -> int:
        """Return how many squares aren't mines."""
        return self.level.columns * self.level.rows - self.mine_count

    def cells(self) -> Iterator[Cell]:
        """Yield every square, row by row."""
        for row in range(self.level.rows):
            for column in range(self.level.columns):
                yield column, row

    def neighbours(self, cell: Cell) -> Iterator[Cell]:
        """Yield the (up to eight) squares around ``cell``."""
        x, y = cell
        for ny in range(y - 1, y + 2):
            for nx in range(x - 1, x + 2):
                if (nx, ny) != cell and 0 <= nx < self.level.columns and 0 <= ny < self.level.rows:
                    yield nx, ny

    def count(self, cell: Cell) -> int:
        """Return how many mines are around ``cell`` (worked out once for each square)."""
        laid, counts = self._counts
        if laid is not self.mines:  # (newly laid)
            counts = {}
            self._counts = (self.mines, counts)
        found = counts.get(cell)
        if found is None:
            found = counts[cell] = sum(1 for n in self.neighbours(cell) if n in self.mines)
        return found

    # ----- input -----

    def pointed(self, x: float, y: float, *, alt: bool) -> None:
        """Uncover (first button) or flag (second) the square clicked; on a number, chord."""
        cell = (int(x), int(y))
        if not (0 <= cell[0] < self.level.columns and 0 <= cell[1] < self.level.rows):
            return
        if cell in self.uncovered:
            self.chord(cell)
        elif alt:
            self.flag(cell)
        else:
            self.uncover(cell)

    # ----- the rules -----

    def flag(self, cell: Cell) -> None:
        """Put a flag on a covered square, or take it off."""
        if self.over or cell in self.uncovered:
            return
        self.flags ^= {cell}

    def uncover(self, cell: Cell) -> None:
        """Uncover a square (a flagged one is left alone); spread across empty ones."""
        if self.over or cell in self.uncovered or cell in self.flags:
            return
        if not self.laid:
            self._lay(cell)
            self.start()
        if cell in self.mines:
            self._blow(cell)
            return
        self._spread(cell)
        if len(self.uncovered) == self.safe_cells:
            self._win()

    def chord(self, cell: Cell) -> None:
        """Uncover every unflagged neighbour of a number with at least that many flags round it.

        (Too many flags means one is wrong, and clearing round it may well blow up.)
        """
        if self.over or cell not in self.uncovered:
            return
        around = list(self.neighbours(cell))
        if sum(1 for n in around if n in self.flags) < self.count(cell):
            return
        for neighbour in around:
            self.uncover(neighbour)
            if self.over:
                return

    def _lay(self, first: Cell) -> None:
        spaces = [cell for cell in self.cells() if cell != first]
        self.mines = frozenset(self.random.sample(spaces, self.level.mines))

    def _spread(self, start: Cell) -> None:
        waiting = deque([start])
        while waiting:
            cell = waiting.popleft()
            if cell in self.uncovered or cell in self.flags:
                continue
            self.uncovered.add(cell)
            self.score += 1
            if self.count(cell) == 0:
                waiting.extend(n for n in self.neighbours(cell) if n not in self.uncovered)

    def _blow(self, cell: Cell) -> None:
        self.blown = cell
        self.end()

    def _win(self) -> None:
        self.flags = set(self.mines)
        self.won = True
        self.end()
