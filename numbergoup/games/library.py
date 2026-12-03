"""The Library: Wits' game, short sliding-block puzzles (no toolkit).

A puzzle is a square board of numbered blocks with one gap. Slide blocks into
the gap until they read in order, with the gap last. Sliding a block that's in
line with the gap pushes the whole run of blocks between them, as one move.
Puzzles are scrambled by random legal moves from the solved board, so every one
can be solved.

Each solved puzzle makes **blueprints** for the Taproom's upgrades
(:mod:`numbergoup.games.upgrades`): harder :class:`Tome` s make more. Playing is
free and unlimited, but only :func:`daily_solves` solves a day are kept; puzzles
after that are practice.

**Wits level** unlocks bigger tomes and keeps more solves a day.

Its state is worked out from ledger entries (:mod:`numbergoup.games.ledger`):

* ``solve`` - ``tome`` (its key) and ``moves``: a puzzle solved and kept.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum

from numbergoup.games.ledger import Entry

GAME = "library"
SOLVE = "solve"

GAP = 0  # the empty square on a board
FIRST_SOLVES = 2  # solves kept a day at Wits level 1
WITS_LEVELS_PER_SOLVE = 4  # one more a day every this many Wits levels
MOST_SOLVES = 6

# The ways a block can slide into the gap, as (row, column) steps.
UP, DOWN, LEFT, RIGHT = (-1, 0), (1, 0), (0, -1), (0, 1)
STEPS = (UP, DOWN, LEFT, RIGHT)


class Tome(Enum):
    """A book of puzzles: (key, name, Wits level needed, board size, blueprints, scramble)."""

    PRIMER = ("primer", "Primer", 1, 3, 1, 60)
    TREATISE = ("treatise", "Treatise", 5, 4, 2, 140)
    CODEX = ("codex", "Codex", 10, 5, 4, 260)

    def __init__(  # noqa: PLR0917 - an Enum member's value arrives as positional arguments
        self, key: str, label: str, wits: int, size: int, blueprints: int, scramble: int
    ) -> None:
        """Unpack the member's value into named attributes."""
        self.key = key
        self.label = label
        self.wits = wits
        self.size = size
        self.blueprints = blueprints
        self.scramble = scramble  # random moves made to mix a fresh board

    @classmethod
    def from_key(cls, key: object) -> Tome | None:
        """Return the tome stored as ``key``, or ``None``."""
        return next((tome for tome in cls if tome.key == key), None)


def daily_solves(wits_level: int) -> int:
    """Return how many solves a day are kept at ``wits_level``."""
    return min(MOST_SOLVES, FIRST_SOLVES + wits_level // WITS_LEVELS_PER_SOLVE)


def solved_board(size: int) -> tuple[int, ...]:
    """Return a ``size`` by ``size`` board in order, with the gap last."""
    return (*range(1, size * size), GAP)


@dataclass
class Puzzle:
    """One board being solved: ``tiles`` are read row by row, and :data:`GAP` is the gap."""

    tome: Tome
    tiles: list[int]
    moves: int = 0

    @classmethod
    def scrambled(cls, tome: Tome, rng: random.Random | None = None) -> Puzzle:
        """Return a fresh board for ``tome``, mixed by random legal moves (never solved)."""
        puzzle = cls(tome, list(solved_board(tome.size)))
        puzzle.mix(rng)
        return puzzle

    def mix(self, rng: random.Random | None = None) -> None:
        """Mix the blocks by the tome's number of random legal moves, never leaving them solved.

        Only legal moves are made, so the board can always be solved again. The count of
        moves starts again from nought.
        """
        rng = rng or random.Random()  # noqa: S311 - how blocks are mixed, not a secret
        mixed = False
        while not mixed:
            last: tuple[int, int] | None = None
            for _ in range(self.tome.scramble):
                choices = [
                    (step, index)
                    for step in STEPS
                    if step != _back(last) and (index := self.source(step)) is not None
                ]
                last, index = rng.choice(choices)
                self._shift(index)
            mixed = not self.solved
        self.moves = 0

    @property
    def size(self) -> int:
        """Return how many blocks a side the board has."""
        return self.tome.size

    @property
    def gap(self) -> int:
        """Return where the gap is."""
        return self.tiles.index(GAP)

    @property
    def solved(self) -> bool:
        """Return whether the blocks are in order."""
        return tuple(self.tiles) == solved_board(self.size)

    def in_place(self) -> int:
        """Return how many blocks are already where they belong."""
        goal = solved_board(self.size)
        return sum(1 for tile, want in zip(self.tiles, goal, strict=True) if tile == want != GAP)

    def can_slide(self, index: int) -> bool:
        """Return whether the block at ``index`` is in line with the gap (and can slide)."""
        if self.solved or not 0 <= index < len(self.tiles) or index == self.gap:
            return False
        row, column = divmod(index, self.size)
        gap_row, gap_column = divmod(self.gap, self.size)
        return row == gap_row or column == gap_column

    def slide(self, index: int) -> bool:
        """Slide the block at ``index`` (and any between it and the gap); return if it moved."""
        if not self.can_slide(index):
            return False
        self._shift(index)
        self.moves += 1
        return True

    def nudge(self, step: tuple[int, int]) -> bool:
        """Slide the block that ``step`` moves into the gap (an arrow key); return if it moved."""
        index = self.source(step)
        return index is not None and self.slide(index)

    def source(self, step: tuple[int, int]) -> int | None:
        """Return the block that moving by ``step`` would bring into the gap, if any."""
        gap_row, gap_column = divmod(self.gap, self.size)
        row, column = gap_row - step[0], gap_column - step[1]
        if 0 <= row < self.size and 0 <= column < self.size:
            return row * self.size + column
        return None

    def _shift(self, index: int) -> None:
        """Move the blocks from ``index`` up to the gap one square towards it."""
        at = self.gap
        stride = 1 if at // self.size == index // self.size else self.size
        step = stride if index > at else -stride  # from the gap towards ``index``
        while at != index:
            self.tiles[at] = self.tiles[at + step]
            at += step
        self.tiles[index] = GAP


def _back(step: tuple[int, int] | None) -> tuple[int, int] | None:
    """Return the step that undoes ``step``."""
    return None if step is None else (-step[0], -step[1])


@dataclass(frozen=True)
class Solve:
    """A puzzle solved and kept."""

    tome: Tome
    moves: int
    at: datetime

    @property
    def blueprints(self) -> int:
        """Return how many blueprints it made."""
        return self.tome.blueprints


@dataclass(frozen=True)
class Library:
    """The Library as its ledger entries make it."""

    solves: tuple[Solve, ...] = field(default_factory=tuple)

    @property
    def blueprints_made(self) -> int:
        """Return every blueprint ever made."""
        return sum(solve.blueprints for solve in self.solves)

    def solved_on(self, day: date) -> int:
        """Return how many solves were kept on ``day`` (in local time)."""
        return sum(1 for solve in self.solves if solve.at.astimezone().date() == day)


def build(entries: list[Entry]) -> Library:
    """Work out the Library from its ledger ``entries`` (any order, any device)."""
    solves = []
    for entry in sorted((e for e in entries if e.game == GAME), key=lambda e: e.order):
        tome = Tome.from_key(entry.data.get("tome"))
        moves = entry.data.get("moves", 0)
        if entry.action == SOLVE and tome is not None:
            solves.append(Solve(tome, moves if isinstance(moves, int) else 0, entry.at))
    return Library(tuple(solves))


def why_not_keep(library: Library, tome: Tome, wits_level: int, day: date) -> str | None:
    """Return why a solve from ``tome`` can't be kept on ``day``, or ``None`` if it can."""
    if wits_level < tome.wits:
        return f"The {tome.label} needs Wits level {tome.wits}."
    if library.solved_on(day) >= daily_solves(wits_level):
        return "Today's puzzles are solved: more are practice until tomorrow."
    return None
