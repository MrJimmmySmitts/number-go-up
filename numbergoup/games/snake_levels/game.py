"""Snake's levels: the rules (no toolkit).

The snake moves as in the classic (:mod:`numbergoup.games.snake`): queued
turns, the tail moving first. What's new:

* **Length is health.** Running into anything solid (a wall, an obstacle, an
  enemy, a locked door) doesn't end the game: the snake **stalls**, does its
  Bite to the thing and loses a cell (Hide may save it). A **grace window**
  follows. Turning in it moves the snake off that way (never back into its
  neck, which is read from the body, since a snake that bumped faces the way it
  bumped); pressing on, or doing nothing until it ends, **bashes again**. A
  thing whose health runs out breaks, and the snake goes on. Every bash does at
  least 1 damage, except to a thing whose toughness is above the snake's Bite
  (a treasure crate).
* **Enemies** move about (:mod:`numbergoup.games.snake_levels.enemies`); one
  that touches the snake bites a cell off its tail, then rests a while.
* A snake with no length left, or that runs into itself, ends the game.
* **Levels.** Each room has a goal
  (:class:`~numbergoup.games.snake_levels.rooms.Goal`). Clearing it scores
  :data:`LEVEL_POINTS` and a point for each cell of length left, then the next
  room waits for the first arrow key. The length carries over.

The score: an apple 1, an enemy or obstacle its worth when beaten, and each
level's points.
"""

from __future__ import annotations

import random
from collections import deque
from collections.abc import Mapping, Sequence

from arcadekit.core import ArcadeGame, Control, Phase

from numbergoup.games.prizes.catalogue import Cosmetic, Slot
from numbergoup.games.snake import COLUMNS, MOST_QUEUED, ROWS, WAYS, Crash, Way
from numbergoup.games.snake_levels.enemies import Sight, next_cell
from numbergoup.games.snake_levels.generate import generate
from numbergoup.games.snake_levels.rooms import HANDMADE, Goal, Room, read
from numbergoup.games.snake_levels.stats import SnakeStats
from numbergoup.games.snake_levels.things import Cell, Kind, Thing

START_LENGTH = 6
SHOWN_CELLS = 3  # a new room's snake is laid out this long, and grows into the rest
LEVEL_POINTS = 10
APPLE_POINTS = 1
CRATE_DROP = 1 / 3  # the chance a broken crate leaves an apple
BITE_REST = 120  # steps an enemy that has bitten keeps off: a second
SLOW_MOVES = 4  # moves a cobweb slows the snake for
SLOW_STEPS = 6  # extra steps a move takes while slowed
TOP = 1
"""The rows above the board, for the level, the goal and the length (the board starts there)."""
BOTTOM = 1
"""The rows under the board, for what Hearth gives the snake."""


def room_for(level: int, rng: random.Random, rooms: Sequence[Room] = HANDMADE) -> Room:
    """Return level ``level``'s room: one of ``rooms``, then one generated from ``rng``."""
    if level <= len(rooms):
        return rooms[level - 1]
    return generate(level - len(rooms), rng)


class SnakeLevels(ArcadeGame):
    """One run of Snake's levels, played with the snake's ``stats`` (from Hearth level)."""

    width = float(COLUMNS)
    height = float(TOP + ROWS + BOTTOM)

    def __init__(
        self, seed: int, stats: SnakeStats | None = None, rooms: Sequence[Room] = HANDMADE
    ) -> None:
        """Start a run in the first of ``rooms`` (generated ones follow them)."""
        super().__init__(seed)
        self.stats = stats or SnakeStats()
        self.rooms = rooms
        self.level = 0
        self.crash: Crash | None = None
        self.worn: Mapping[Slot, Cosmetic] = {}  # what it's drawn in (the rules don't read it)
        self.body: deque[Cell] = deque()
        self.grow = START_LENGTH
        # Each room sets these afresh (_next_level).
        self.room = rooms[0] if rooms else HANDMADE[0]
        self.things: list[Thing] = []
        self.way = Way.RIGHT
        self.turns: deque[Way] = deque()
        self.apples: list[Cell] = []
        self.eaten = 0
        self.door_open = False
        self.stall = 0  # steps left in the grace window (0: not stalled)
        self.bash_now = False
        self.slow = 0  # moves left slowed by a cobweb
        self.bumped: Cell | None = None  # what the snake is stalled against
        self._since_move = 0
        self._next_level()

    # ----- what the UI reads -----

    @property
    def head(self) -> Cell:
        """Return the head's cell."""
        return self.body[0]

    @property
    def length(self) -> int:
        """Return the snake's length (its health): the cells shown and those still to grow."""
        return len(self.body) + self.grow

    @property
    def stalled(self) -> bool:
        """Return whether the snake is stalled against something, in its grace window."""
        return self.stall > 0

    @property
    def steps_per_move(self) -> int:
        """Return how many steps pass between moves (more in a cobweb)."""
        return self.room.steps + (SLOW_STEPS if self.slow else 0)

    @property
    def enemies(self) -> list[Thing]:
        """Return the enemies still on the board."""
        return [thing for thing in self.things if thing.kind.enemy]

    def back(self, way: Way) -> bool:
        """Return whether ``way`` leads straight back into the snake's neck.

        After a bump the snake faces the way it bumped but hasn't moved, so the way
        it came is read from its body, not from where it faces.
        """
        if len(self.body) < 2:
            return False
        (x, y), (neck_x, neck_y) = self.body[0], self.body[1]
        return (way.across, way.down) == (neck_x - x, neck_y - y)

    def thing_at(self, cell: Cell) -> Thing | None:
        """Return the thing at ``cell``, or ``None``."""
        return next((thing for thing in self.things if thing.cell == cell), None)

    # ----- input -----

    def pressed(self, control: Control) -> None:
        """Queue a turn, set off on the first, or bash again in a stall."""
        way = WAYS.get(control)
        if way is None:
            return
        if self.phase is Phase.READY:
            if not way.opposite(self.way):
                self.way = way
            self.start()
            return
        if self.stalled and way is self.way and not self.turns:
            self.bash_now = True
            return
        last = self.turns[-1] if self.turns else self.way
        if way is last or way.opposite(last) or len(self.turns) >= MOST_QUEUED:
            return
        if not self.turns and self.back(way):
            return
        self.turns.append(way)

    def pointed(self, x: float, y: float, *, alt: bool) -> None:
        """Set off the way it faces, on a click or tap."""
        del x, y, alt
        self.start()

    # ----- the rules -----

    def update(self) -> None:
        """Move the snake when it's time (or bash again), then the enemies."""
        if self.stalled:
            self._drop_turns_back()
            if self.turns or self.bash_now or self.stall == 1:
                self.stall = 0
                self.move()
            else:
                self.stall -= 1
        else:
            self._since_move += 1
            if self._since_move >= self.steps_per_move:
                self.move()
        if self.phase is Phase.PLAYING:
            self._move_enemies()

    def move(self) -> None:
        """Move the snake one cell, or run into what's there."""
        self._since_move = 0
        self.bash_now = False
        self._drop_turns_back()
        if self.turns:
            self.way = self.turns.popleft()
        x, y = self.head
        ahead = (x + self.way.across, y + self.way.down)
        if not (0 <= ahead[0] < COLUMNS and 0 <= ahead[1] < ROWS):
            self._bump(ahead, None)
            return
        thing = self.thing_at(ahead)
        if thing is not None and thing.kind is Kind.DOOR and self.door_open:
            self._clear()
            return
        if thing is not None and thing.kind.solid:
            self._bump(ahead, thing)
            return
        body = list(self.body) if self.grow else list(self.body)[:-1]  # the tail moves first
        if ahead in body:
            self._end(ahead, "self")
            return
        self.body.appendleft(ahead)
        if self.grow:
            self.grow -= 1
        else:
            self.body.pop()
        if self.slow:
            self.slow -= 1
        if thing is not None:  # a cobweb: torn, and it slows the snake a while
            self.things.remove(thing)
            self.slow = SLOW_MOVES
        if ahead in self.apples:
            self._eat(ahead)

    def _drop_turns_back(self) -> None:
        """Drop queued turns that a bump left pointing back into the neck.

        A turn queued after one that ran into something would follow a move that
        never happened (up into a stone, then left: left is now the neck).
        """
        while self.turns and self.back(self.turns[0]):
            self.turns.popleft()

    def _bump(self, cell: Cell, thing: Thing | None) -> None:
        """Run into ``thing`` (``None``: a wall): harm it, lose length, stall unless it broke."""
        self.bumped = cell
        broke = thing is not None and thing.harm(self.stats.damage)
        if self.random.random() >= self.stats.save_chance:
            self.lose_cell()
        if self.over:
            return
        if thing is not None and broke:
            self._broke(thing)
        else:
            self.stall = self.stats.window

    def _broke(self, thing: Thing) -> None:
        self.things.remove(thing)
        self.bumped = None
        self.score += thing.points
        if thing.kind is Kind.CRATE and (thing.treasure or self.random.random() < CRATE_DROP):
            self.apples.append(thing.cell)
        if self.room.goal is Goal.ENEMIES and not self.enemies:
            self._clear()

    def lose_cell(self) -> None:
        """Lose a cell of length (from what's still to grow, then the tail); none left ends it."""
        if self.grow:
            self.grow -= 1
        elif len(self.body) > 1:
            self.body.pop()
        else:
            self._end(self.head, "worn")

    def _eat(self, cell: Cell) -> None:
        self.apples.remove(cell)
        self.score += APPLE_POINTS
        self.eaten += 1
        self.grow += self.stats.growth
        if self.room.goal is Goal.APPLES and self.eaten >= self.room.apples:
            self._clear()
            return
        if self.room.goal is Goal.DOOR and self.eaten >= self.room.apples:
            self.door_open = True
        if not self.apples:
            self._place_apple()

    def _move_enemies(self) -> None:
        sight = Sight(frozenset(self.body), self.body[-1], tuple(self.apples), self.stats.notice)
        for thing in self.enemies:
            thing.rest = max(thing.rest - 1, 0)
            thing.since_move += 1
            if thing.since_move < thing.kind.steps:
                continue
            thing.since_move = 0
            cell = next_cell(thing, self, sight, self.random)
            if cell is None:
                continue
            if cell in self.body:
                self._bitten(thing)
                if self.over:
                    return
                continue
            thing.cell = cell
            if thing.kind in (Kind.MOTH, Kind.VACUUM) and cell in self.apples:
                self.apples.remove(cell)
                if not self.apples:
                    self._place_apple()

    def _bitten(self, thing: Thing) -> None:
        """``thing`` bites a cell off the snake's tail, turns away and rests."""
        self.lose_cell()
        thing.rest = BITE_REST
        thing.way = (-thing.way[0], -thing.way[1])

    def blocked(self, cell: Cell) -> bool:
        """Return whether an enemy can't move into ``cell`` (off the board, or something there)."""
        x, y = cell
        if not (0 <= x < COLUMNS and 0 <= y < ROWS):
            return True
        thing = self.thing_at(cell)
        return thing is not None and thing.kind.solid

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
        length = self.length
        x, y = layout.start
        shown = min(length, SHOWN_CELLS)
        self.body = deque((x - i, y) for i in range(shown))
        self.grow = length - shown
        self.way = Way.RIGHT
        self.turns = deque()
        self.apples = []
        self.eaten = 0
        self.door_open = False
        self.stall = 0
        self.bash_now = False
        self.slow = 0
        self.bumped = None
        self._since_move = 0
        self._place_apple()

    def _place_apple(self) -> None:
        taken = set(self.body) | {thing.cell for thing in self.things} | set(self.apples)
        free = [(x, y) for y in range(ROWS) for x in range(COLUMNS) if (x, y) not in taken]
        if free:
            self.apples.append(self.random.choice(free))

    def _end(self, cell: Cell, into: str) -> None:
        self.crash = Crash(cell, into)
        self.end()
