"""The endless rooms after the handmade ones, made from the cast (no toolkit).

Each is drawn from the game's own seeded randomness, so a game replays exactly.
They get harder as the run goes on: more stones and enemies, more apples wanted,
a faster snake. A stone never cuts the board in two, so every free cell (and
the door) can be reached from the start: a stone is a wall to go round.
"""

from __future__ import annotations

import random
from collections import deque

from numbergoup.games.snake import COLUMNS, ROWS
from numbergoup.games.snake_levels.rooms import START, TREASURE, Goal, Room
from numbergoup.games.snake_levels.things import Cell, Kind

START_CELL = (4, ROWS // 2 - 1)
CLEAR_ROW = range(1, 9)  # the start row's cells kept free, so the snake can set off
MOST_SEGMENTS = 8
MOST_ENEMIES = 8
FASTEST_STEPS = 8
WANDERERS = (Kind.BUNNY, Kind.BEETLE, Kind.MOTH, Kind.MOUSE)
VACUUM_EVERY = 5  # every fifth generated room has a robot vacuum


def generate(depth: int, rng: random.Random) -> Room:
    """Return the ``depth``-th generated room (from 1), drawn from ``rng``."""
    grid = [[" "] * COLUMNS for _ in range(ROWS)]
    x, y = START_CELL
    grid[y][x] = START
    protected = {(column, y) for column in CLEAR_ROW}
    for _ in range(min(2 + depth // 2, MOST_SEGMENTS)):
        _add_stones(grid, rng, protected)
    goal = rng.choice(list(Goal))
    if goal is Goal.DOOR:
        _scatter(grid, rng, protected, Kind.DOOR.char, 1)
    _scatter(grid, rng, protected, TREASURE, 1)
    _scatter(grid, rng, protected, Kind.CRATE.char, 4 + rng.randrange(3))
    _scatter(grid, rng, protected, Kind.DUST.char, 3)
    _scatter(grid, rng, protected, Kind.COBWEB.char, 2)
    enemies = min(2 + depth // 2, MOST_ENEMIES)
    for _ in range(enemies):
        _scatter(grid, rng, protected, rng.choice(WANDERERS).char, 1)
    if depth % VACUUM_EVERY == 0:
        _scatter(grid, rng, protected, Kind.VACUUM.char, 1)
    return Room(
        f"Room {depth}",
        tuple("".join(row).rstrip() for row in grid),
        goal,
        apples=8 + min(depth, 8),
        steps=max(12 - depth // 2, FASTEST_STEPS),
    )


def _free(grid: list[list[str]], protected: set[Cell]) -> list[Cell]:
    return [
        (x, y)
        for y in range(ROWS)
        for x in range(COLUMNS)
        if grid[y][x] == " " and (x, y) not in protected
    ]


def _scatter(
    grid: list[list[str]], rng: random.Random, protected: set[Cell], char: str, count: int
) -> None:
    free = _free(grid, protected)
    for x, y in rng.sample(free, min(count, len(free))):
        grid[y][x] = char


def _add_stones(grid: list[list[str]], rng: random.Random, protected: set[Cell]) -> None:
    """Add a short line of stones, unless it would cut part of the board off."""
    length = rng.randrange(3, 7)
    across = rng.random() < 0.5
    x = rng.randrange(COLUMNS - (length if across else 0))
    y = rng.randrange(ROWS - (0 if across else length))
    cells = [(x + i, y) if across else (x, y + i) for i in range(length)]
    if any(grid[cy][cx] != " " or (cx, cy) in protected for cx, cy in cells):
        return
    for cx, cy in cells:
        grid[cy][cx] = Kind.STONE.char
    if not _all_reachable(grid):
        for cx, cy in cells:
            grid[cy][cx] = " "


def _all_reachable(grid: list[list[str]]) -> bool:
    """Return whether every cell that isn't a stone can be reached from the start."""
    open_cells = {
        (x, y) for y in range(ROWS) for x in range(COLUMNS) if grid[y][x] != Kind.STONE.char
    }
    seen = {START_CELL}
    queue = deque([START_CELL])
    while queue:
        x, y = queue.popleft()
        for step in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if step in open_cells and step not in seen:
                seen.add(step)
                queue.append(step)
    return seen == open_cells
