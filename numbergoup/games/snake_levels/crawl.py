"""The snake's own rules: moving, bumping into things and being bitten (no toolkit).

The snake moves as in the classic (:mod:`numbergoup.games.snake`): queued
turns, the tail moving first. What's new:

* **Length is health.** Running into anything solid doesn't end the game: the
  snake **stalls**, does its Bite to the thing and loses a cell (Hide may save
  it). A **grace window** follows. Turning in it moves the snake off that way
  (never back into its neck, which is read from the body, since a snake that
  bumped faces the way it bumped); pressing on, or doing nothing until it ends,
  **bashes again**. A thing whose health runs out breaks, and the snake goes
  on. Every bash does at least 1 damage, except to a thing whose toughness is
  above the snake's Bite (a treasure crate).
* **Enemies** move about (:mod:`numbergoup.games.snake_levels.enemies`); one
  that touches the snake bites a cell off its tail, then rests a while.
* **Pickups** (:mod:`numbergoup.games.snake_levels.pickups`) feed the snake, and
  some give it an effect for a while (:attr:`Crawler.effects`): a chilli makes
  bumps free and its Bite twice as hard, a thimble blocks the next few bites or
  bumps, cheese keeps mice and moths off.
* **Keys** are picked up by passing over them. Running into a locked door or a
  chest with one uses it and opens it (a chest leaves a golden apple); without
  one the snake stalls, but loses nothing: a lock never harms it.
* A snake with no length left, or that runs into itself, ends the game.

:class:`Crawler` keeps the snake and these rules; a subclass says where things
and food are, which enemies move, and what reaching a cell leads to.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping

from arcadekit.core import ArcadeGame, Control, Phase

from numbergoup.games.prizes.catalogue import Cosmetic, Slot
from numbergoup.games.snake import MOST_QUEUED, WAYS, Crash, Way
from numbergoup.games.snake_levels.effects import Effects
from numbergoup.games.snake_levels.enemies import Sight, next_cell
from numbergoup.games.snake_levels.pickups import CHILLI_BITE, Food
from numbergoup.games.snake_levels.stats import SnakeStats
from numbergoup.games.snake_levels.things import Cell, Kind, Thing

SHOWN_CELLS = 3  # a snake laid out afresh is this long, and grows into the rest
CRATE_DROP = 1 / 3  # the chance a broken crate leaves an apple
BITE_REST = 120  # steps an enemy that has bitten keeps off: a second
SLOW_MOVES = 4  # moves a cobweb slows the snake for
SLOW_STEPS = 10  # extra steps a move takes while slowed
TAKERS = (Kind.MOTH, Kind.VACUUM)
"""The enemies that take the food they move onto."""


class Crawler(ArcadeGame):
    """The snake and its rules, played with its ``stats`` (from the character's level).

    A subclass gives :attr:`pace`, :attr:`enemies`, :meth:`thing_at`,
    :meth:`remove`, :meth:`food_at`, :meth:`take_food`, :meth:`add_food` and
    :meth:`food_in_sight`, :meth:`relocate` and :meth:`arrived`.
    """

    def __init__(self, seed: int, stats: SnakeStats | None = None) -> None:
        """Start a game with ``stats`` (the plain snake if none); lay the snake out next."""
        super().__init__(seed)
        self.stats = stats or SnakeStats()
        self.crash: Crash | None = None
        self.worn: Mapping[Slot, Cosmetic] = {}  # what it's drawn in (the rules don't read it)
        self.body: deque[Cell] = deque()
        self.grow = 0
        self.way = Way.RIGHT
        self.turns: deque[Way] = deque()
        self.stall = 0  # steps left in the grace window (0: not stalled)
        self.bash_now = False
        self.slow = 0  # moves left slowed by a cobweb
        self.bumped: Cell | None = None  # what the snake is stalled against
        self.effects = Effects()
        self.keys = 0  # keys held
        self.chests = 0  # chests opened
        self._since_move = 0

    # ----- what a subclass says -----

    @property
    def pace(self) -> int:
        """Return how many steps pass between moves, before a cobweb slows it."""
        raise NotImplementedError

    @property
    def enemies(self) -> list[Thing]:
        """Return the enemies that move now."""
        raise NotImplementedError

    def thing_at(self, cell: Cell) -> Thing | None:
        """Return the thing at ``cell``, or ``None``."""
        raise NotImplementedError

    def remove(self, thing: Thing) -> None:
        """Take ``thing`` off the board (broken, or a cobweb torn)."""
        raise NotImplementedError

    def food_at(self, cell: Cell) -> Food | None:
        """Return the food at ``cell``, or ``None``."""
        raise NotImplementedError

    def take_food(self, cell: Cell) -> None:
        """Take the food at ``cell`` away."""
        raise NotImplementedError

    def add_food(self, cell: Cell, food: Food = Food.APPLE) -> None:
        """Put ``food`` at ``cell`` (a crate's drop)."""
        raise NotImplementedError

    def food_in_sight(self) -> tuple[Cell, ...]:
        """Return the food the enemies can see."""
        raise NotImplementedError

    def relocate(self, thing: Thing, cell: Cell) -> None:
        """Move an enemy to ``cell``."""
        raise NotImplementedError

    def arrived(self, cell: Cell) -> None:
        """Note the head reaching ``cell``."""
        raise NotImplementedError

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
        return self.pace + (SLOW_STEPS if self.slow else 0)

    def back(self, way: Way) -> bool:
        """Return whether ``way`` leads straight back into the snake's neck.

        After a bump the snake faces the way it bumped but hasn't moved, so the way
        it came is read from its body, not from where it faces.
        """
        if len(self.body) < 2:
            return False
        (x, y), (neck_x, neck_y) = self.body[0], self.body[1]
        return (way.across, way.down) == (neck_x - x, neck_y - y)

    def has_food(self, cell: Cell) -> bool:
        """Return whether there's food at ``cell``."""
        return self.food_at(cell) is not None

    def blocked(self, cell: Cell) -> bool:
        """Return whether an enemy can't move into ``cell``: anything is there.

        Even a cobweb or a key: an enemy moved onto one would take its place.
        """
        return self.thing_at(cell) is not None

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

    def lay_out(self, start: Cell, length: int) -> None:
        """Lay a ``length`` long snake out leftwards from ``start``, heading right, still."""
        x, y = start
        shown = max(min(length, SHOWN_CELLS), 1)
        self.body = deque((x - i, y) for i in range(shown))
        self.grow = length - shown
        self.way = Way.RIGHT
        self.turns = deque()
        self.stall = 0
        self.bash_now = False
        self.slow = 0
        self.bumped = None
        self._since_move = 0

    def update(self) -> None:
        """Count the effects down, move the snake when it's time (or bash again), then enemies."""
        self.effects.tick()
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
        thing = self.thing_at(ahead)
        if thing is not None and thing.kind.locked:
            self._unlock(ahead, thing)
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
        if thing is not None:
            self._pass_over(thing)
        food = self.food_at(ahead)
        if food is not None:
            self._eat(ahead, food)
        self.arrived(ahead)

    def lose_cell(self) -> None:
        """Lose a cell of length (from what's still to grow, then the tail); none left ends it."""
        if self.grow:
            self.grow -= 1
        elif len(self.body) > 1:
            self.body.pop()
        else:
            self._end(self.head, "worn")

    def _drop_turns_back(self) -> None:
        """Drop queued turns that a bump left pointing back into the neck.

        A turn queued after one that ran into something would follow a move that
        never happened (up into a stone, then left: left is now the neck).
        """
        while self.turns and self.back(self.turns[0]):
            self.turns.popleft()

    def _eat(self, cell: Cell, food: Food) -> None:
        """Eat ``food`` at ``cell``: its points, its length, and its effect if it has one."""
        self.take_food(cell)
        self.score += food.points
        self.grow += food.growth(self.stats.appetite)
        self.effects.start(food)

    def _pass_over(self, thing: Thing) -> None:
        """Pass over ``thing``: a key is picked up, a cobweb torn (and it slows the snake)."""
        self.remove(thing)
        if thing.kind is Kind.KEY:
            self.keys += 1
        else:
            self.slow = SLOW_MOVES

    def _unlock(self, cell: Cell, thing: Thing) -> None:
        """Open a locked door or chest with a key, or stall at it, losing nothing."""
        self.bumped = cell
        if not self.keys:
            self.stall = self.stats.window
            return
        self.keys -= 1
        self.remove(thing)
        self.bumped = None
        self.score += thing.points
        if thing.kind is Kind.CHEST:
            self.chests += 1
            self.add_food(cell, Food.GOLDEN)

    def _bump(self, cell: Cell, thing: Thing) -> None:
        """Run into ``thing``: harm it, lose length, and stall unless it broke.

        A chilli doubles the bash and saves the length; a thimble saves it too.
        """
        self.bumped = cell
        hot = self.effects.on(Food.CHILLI)
        broke = thing.harm(self.stats.damage * (CHILLI_BITE if hot else 1))
        if not hot and not self.effects.block() and self.random.random() >= self.stats.save_chance:
            self.lose_cell()
        if self.over:
            return
        if broke:
            self._broke(thing)
        else:
            self.stall = self.stats.window

    def _broke(self, thing: Thing) -> None:
        self.remove(thing)
        self.bumped = None
        self.score += thing.points
        if thing.kind is Kind.CRATE and (thing.treasure or self.random.random() < CRATE_DROP):
            self.add_food(thing.cell)

    def _move_enemies(self) -> None:
        sight = Sight(
            frozenset(self.body),
            self.body[-1],
            self.food_in_sight(),
            self.stats.notice,
            calm=self.effects.on(Food.CHEESE),
        )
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
            self.relocate(thing, cell)
            if thing.kind in TAKERS and self.has_food(cell):
                self.take_food(cell)

    def _bitten(self, thing: Thing) -> None:
        """``thing`` bites a cell off the tail (unless a thimble blocks it), turns and rests."""
        if not self.effects.block():
            self.lose_cell()
        thing.rest = BITE_REST
        thing.way = (-thing.way[0], -thing.way[1])

    def _end(self, cell: Cell, into: str) -> None:
        self.crash = Crash(cell, into)
        self.end()
