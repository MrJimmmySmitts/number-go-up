"""The open world as a run has left it: every chunk found so far, changed (no toolkit).

A chunk is made the first time anything looks at it
(:func:`~numbergoup.games.snake_levels.chunks.make_chunk`) and then kept for the
run, so what changes in it (a crate broken, an apple eaten, an enemy moved)
stays changed. An enemy that walks into another chunk moves into that chunk's
things. Lists come out in order of cell, so a game replays exactly.
"""

from __future__ import annotations

from numbergoup.games.snake_levels.chunks import (
    DEN_KEY,
    Chunk,
    ChunkKey,
    Maker,
    chunk_of,
    make_chunk,
)
from numbergoup.games.snake_levels.maps import SIZE
from numbergoup.games.snake_levels.pickups import Food
from numbergoup.games.snake_levels.things import Cell, Thing

NEAR = 2
"""How many chunks round the head's own are near enough to move (the view is inside them)."""


class World:
    """The chunks a run has found, each as it is now."""

    def __init__(self, seed: int, maker: Maker = make_chunk) -> None:
        """Start a world for a run with ``seed``; ``maker`` makes each chunk."""
        self.seed = seed
        self.maker = maker
        self.chunks: dict[ChunkKey, Chunk] = {}

    @property
    def start(self) -> Cell:
        """Return where the snake's head starts: the den's start, or its middle."""
        return self.chunk(DEN_KEY).start or (SIZE // 2, SIZE // 2)

    def chunk(self, key: ChunkKey) -> Chunk:
        """Return the chunk at ``key``, making it the first time."""
        found = self.chunks.get(key)
        if found is None:
            found = self.chunks[key] = self.maker(self.seed, key)
        return found

    def chunk_at(self, cell: Cell) -> Chunk:
        """Return the chunk ``cell`` is in."""
        return self.chunk(chunk_of(cell))

    def around(self, cell: Cell) -> list[Chunk]:
        """Return the chunks within :data:`NEAR` of the one ``cell`` is in, in order."""
        across, down = chunk_of(cell)
        return [
            self.chunk((across + dx, down + dy))
            for dy in range(-NEAR, NEAR + 1)
            for dx in range(-NEAR, NEAR + 1)
        ]

    def made_over(self, corner: Cell, width: int, height: int) -> list[Chunk]:
        """Return the chunks already made that overlap the box at ``corner`` (making none)."""
        left, top = chunk_of(corner)
        right, bottom = chunk_of((corner[0] + width - 1, corner[1] + height - 1))
        keys = [(x, y) for y in range(top, bottom + 1) for x in range(left, right + 1)]
        return [self.chunks[key] for key in keys if key in self.chunks]

    # ----- things -----

    def thing_at(self, cell: Cell) -> Thing | None:
        """Return the thing at ``cell``, or ``None``."""
        return self.chunk_at(cell).things.get(cell)

    def remove(self, thing: Thing) -> None:
        """Take ``thing`` out of the world."""
        self.chunk_at(thing.cell).things.pop(thing.cell, None)

    def move(self, thing: Thing, cell: Cell) -> None:
        """Move ``thing`` to ``cell``, into another chunk if it's crossed into one."""
        self.remove(thing)
        thing.cell = cell
        self.chunk_at(cell).things[cell] = thing

    def enemies_near(self, cell: Cell) -> list[Thing]:
        """Return the enemies in the chunks :meth:`around` ``cell``, in order of cell."""
        found = [
            thing
            for chunk in self.around(cell)
            for thing in chunk.things.values()
            if thing.kind.enemy
        ]
        return sorted(found, key=lambda thing: (thing.cell[1], thing.cell[0]))

    # ----- food -----

    def food_at(self, cell: Cell) -> Food | None:
        """Return the food at ``cell``, or ``None``."""
        return self.chunk_at(cell).food.get(cell)

    def take_food(self, cell: Cell) -> None:
        """Take the food at ``cell`` away: it doesn't grow back."""
        self.chunk_at(cell).food.pop(cell, None)

    def add_food(self, cell: Cell, food: Food = Food.APPLE) -> None:
        """Put ``food`` at ``cell``."""
        self.chunk_at(cell).food[cell] = food

    def food_near(self, cell: Cell) -> tuple[Cell, ...]:
        """Return the food in the chunks :meth:`around` ``cell``, in order of cell."""
        found = [food for chunk in self.around(cell) for food in chunk.food]
        return tuple(sorted(found, key=lambda food: (food[1], food[0])))
