"""Small open worlds the snake's tests share. Not a test module itself (no ``test_`` prefix)."""

from __future__ import annotations

from typing import Any

from arcadekit.core import Control

from numbergoup.games.snake_levels.chunks import DEN_KEY, Chunk, ChunkKey, Maker
from numbergoup.games.snake_levels.maps import SIZE, read_map
from numbergoup.games.snake_levels.roam import Roam
from numbergoup.games.snake_levels.stats import SnakeStats
from numbergoup.games.snake_levels.things import Thing
from numbergoup.palette import LIGHT

EMPTY = ("",) * SIZE
START_ROW = 8
START_CELL = (4, START_ROW)  # where ``den``'s start is


def maps(rows_by_key: dict[ChunkKey, tuple[str, ...]]) -> Maker:
    """Return a maker that reads the given maps, and makes every other chunk empty."""

    def make(seed: int, key: ChunkKey) -> Chunk:
        del seed
        read = read_map(rows_by_key.get(key, EMPTY), (key[0] * SIZE, key[1] * SIZE))
        return Chunk(key, {t.cell: t for t in read.things}, dict(read.food), read.start)

    return make


def den(row: str) -> tuple[str, ...]:
    """Return a den that's empty but for ``row``, the start's row (the start at x 4)."""
    return tuple(row if y == START_ROW else "" for y in range(SIZE))


class Steady(Roam):
    """A run whose snake moves every :attr:`steps` steps, whatever the ring."""

    steps = 4

    @property
    def pace(self) -> int:
        """Return the steps between moves: :attr:`steps`."""
        return self.steps


def play(
    row: str,
    stats: SnakeStats | None = None,
    more: dict[ChunkKey, tuple[str, ...]] | None = None,
    speed: int = 4,
) -> Steady:
    """Return a run in an empty world but for the den's ``row`` and ``more``, set off right.

    ``speed``: the steps between the snake's moves (1000 keeps it all but still).
    """
    game = Steady(1, stats, maker=maps({DEN_KEY: den(row), **(more or {})}))
    game.steps = speed
    tap(game, Control.RIGHT)
    return game


def tap(game: Roam, control: Control) -> None:
    """Press and let go of ``control``."""
    game.press(control)
    game.release(control)


def steps(game: Roam, count: int) -> None:
    """Play ``count`` steps."""
    for _ in range(count):
        game.step()


class Recorder:
    """A sketch that notes what it's asked to draw."""

    def __init__(self, colours: Any = LIGHT) -> None:
        self.colours = colours
        self.marks: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []

    def __getattr__(self, name: str) -> Any:
        def mark(*args: Any, **kwargs: Any) -> float:
            self.marks.append((name, args, kwargs))
            return 10.0

        return mark

    def named(self, name: str) -> list[tuple[Any, ...]]:
        return [args for kind, args, _ in self.marks if kind == name]

    def words(self) -> list[str]:
        return [args[2] for args in self.named("text")]


def put(game: Roam, *things: Thing) -> None:
    """Put ``things`` into the run's world."""
    for thing in things:
        game.world.chunk_at(thing.cell).things[thing.cell] = thing
