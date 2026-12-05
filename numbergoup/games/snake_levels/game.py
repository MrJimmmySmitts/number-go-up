"""Snake's levels: rooms with goals, one after another (no toolkit).

The snake and its rules are the crawler's (:mod:`numbergoup.games.snake_levels.crawl`):
length is health, bumps stall it, enemies bite. What the levels add:

* **Rooms.** Each room has a board (off its edge is a wall) and a goal
  (:class:`~numbergoup.games.snake_levels.rooms.Goal`). Clearing it scores
  :data:`LEVEL_POINTS` and a point for each cell of length left, then the next
  room waits for the first arrow key. The length carries over.
* **One apple at a time**: eaten or taken, another appears on a free cell.
* **Doors** open after the room's apples; walking into an open one clears it.

The score: an apple 1, an enemy or obstacle its worth when beaten, and each
level's points.
"""

from __future__ import annotations

import random
from collections.abc import Sequence

from arcadekit.core import Phase

from numbergoup.games.snake import COLUMNS, ROWS
from numbergoup.games.snake_levels.crawl import Crawler
from numbergoup.games.snake_levels.generate import generate
from numbergoup.games.snake_levels.rooms import HANDMADE, Goal, Room, read
from numbergoup.games.snake_levels.stats import SnakeStats
from numbergoup.games.snake_levels.things import Cell, Kind, Thing

START_LENGTH = 6
LEVEL_POINTS = 10
TOP = 1
"""The rows above the board, for the level, the goal and the length (the board starts there)."""
BOTTOM = 1
"""The rows under the board, for what Hearth gives the snake."""


def room_for(level: int, rng: random.Random, rooms: Sequence[Room] = HANDMADE) -> Room:
    """Return level ``level``'s room: one of ``rooms``, then one generated from ``rng``."""
    if level <= len(rooms):
        return rooms[level - 1]
    return generate(level - len(rooms), rng)


class SnakeLevels(Crawler):
    """One run of Snake's levels, played with the snake's ``stats`` (from Hearth level)."""

    width = float(COLUMNS)
    height = float(TOP + ROWS + BOTTOM)

    def __init__(
        self, seed: int, stats: SnakeStats | None = None, rooms: Sequence[Room] = HANDMADE
    ) -> None:
        """Start a run in the first of ``rooms`` (generated ones follow them)."""
        super().__init__(seed, stats)
        self.rooms = rooms
        self.level = 0
        self.grow = START_LENGTH
        # Each room sets these afresh (_next_level).
        self.room = rooms[0] if rooms else HANDMADE[0]
        self.things: list[Thing] = []
        self.apples: list[Cell] = []
        self.eaten = 0
        self.door_open = False
        self._next_level()

    # ----- the board -----

    @property
    def pace(self) -> int:
        """Return the room's steps between moves."""
        return self.room.steps

    @property
    def enemies(self) -> list[Thing]:
        """Return the enemies still on the board."""
        return [thing for thing in self.things if thing.kind.enemy]

    def thing_at(self, cell: Cell) -> Thing | None:
        """Return the thing at ``cell``, or ``None``."""
        return next((thing for thing in self.things if thing.cell == cell), None)

    def remove(self, thing: Thing) -> None:
        """Take ``thing`` off the board."""
        self.things.remove(thing)

    def has_food(self, cell: Cell) -> bool:
        """Return whether the apple is at ``cell``."""
        return cell in self.apples

    def take_food(self, cell: Cell) -> None:
        """Take the apple at ``cell`` away."""
        self.apples.remove(cell)

    def add_food(self, cell: Cell) -> None:
        """Put an apple at ``cell``."""
        self.apples.append(cell)

    def food_in_sight(self) -> tuple[Cell, ...]:
        """Return the apples (the whole room is in sight)."""
        return tuple(self.apples)

    def outside(self, cell: Cell) -> bool:
        """Return whether ``cell`` is off the board: a wall."""
        x, y = cell
        return not (0 <= x < COLUMNS and 0 <= y < ROWS)

    def walk_into(self, cell: Cell, thing: Thing) -> bool:
        """Clear the room on reaching an open door."""
        del cell
        if thing.kind is Kind.DOOR and self.door_open:
            self._clear()
            return True
        return False

    def ate(self, cell: Cell) -> None:
        """Count the apple towards the goal, and set out another."""
        del cell
        self.eaten += 1
        if self.room.goal is Goal.APPLES and self.eaten >= self.room.apples:
            self._clear()
            return
        if self.room.goal is Goal.DOOR and self.eaten >= self.room.apples:
            self.door_open = True
        if not self.apples:
            self._place_apple()

    def beaten(self, thing: Thing) -> None:
        """Clear a room whose goal is beating every enemy, once they're all beaten."""
        del thing
        if self.room.goal is Goal.ENEMIES and not self.enemies:
            self._clear()

    def taken(self, cell: Cell) -> None:
        """Set out another apple once an enemy has taken the last."""
        del cell
        if not self.apples:
            self._place_apple()

    # ----- levels -----

    def _clear(self) -> None:
        """Clear the level: its points and the length left; then the next room waits."""
        self.score += LEVEL_POINTS + self.length
        self._next_level()
        self.phase = Phase.READY

    def _next_level(self) -> None:
        self.level += 1
        self.room = room_for(self.level, self.random, self.rooms)
        layout = read(self.room)
        self.things = list(layout.things)
        self.lay_out(layout.start, self.length)
        self.apples = []
        self.eaten = 0
        self.door_open = False
        self._place_apple()

    def _place_apple(self) -> None:
        taken = set(self.body) | {thing.cell for thing in self.things} | set(self.apples)
        free = [(x, y) for y in range(ROWS) for x in range(COLUMNS) if (x, y) not in taken]
        if free:
            self.apples.append(self.random.choice(free))
