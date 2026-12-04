"""A ball bouncing off walls, boxes and posts (no toolkit); Brick Breaker and Pinball share it.

The solids a ball can hit are a :class:`Wall` (a line segment, such as a table's
edge or a flipper), a :class:`Box` (such as a brick or a paddle) and a
:class:`Post` (a round one, such as a bumper). Each has a ``tag`` the game uses
to tell them apart and a ``bounce`` (1 keeps all the ball's speed off it, less
deadens it).

:func:`move` moves a :class:`Ball` one game step. It goes in small enough
pieces (:func:`pieces`) that the ball never moves more than half its radius at
once, so however fast it goes it can't pass through anything thin.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

from numbergoup.games.arcade.vector import Vec

MOST_PUSHES = 4  # how many overlaps are put right per piece of a move
NUDGE = 1e-6  # pushed a hair further out than touching, so it isn't hit again at once


@dataclass(frozen=True)
class Wall:
    """A line segment from ``a`` to ``b``."""

    a: Vec
    b: Vec
    tag: str = "wall"
    bounce: float = 1.0


@dataclass(frozen=True)
class Box:
    """An upright rectangle (``top`` is above ``bottom``: smaller ``y``)."""

    left: float
    top: float
    right: float
    bottom: float
    tag: str = "box"
    bounce: float = 1.0

    @property
    def centre(self) -> Vec:
        """Return its middle."""
        return Vec((self.left + self.right) / 2, (self.top + self.bottom) / 2)


@dataclass(frozen=True)
class Post:
    """A round post at ``centre``."""

    centre: Vec
    radius: float
    tag: str = "post"
    bounce: float = 1.0


Solid = Wall | Box | Post


@dataclass(frozen=True)
class Hit:
    """A ball overlapping ``solid``: the way out (``normal``, length 1) and how far in it is."""

    solid: Solid
    normal: Vec
    depth: float


@dataclass
class Ball:
    """A ball: where it is, its velocity (units a step) and its radius."""

    position: Vec
    velocity: Vec
    radius: float
    hits: list[Hit] = field(default_factory=list)  # what it hit in the last move


def closest_on_wall(point: Vec, a: Vec, b: Vec) -> Vec:
    """Return the point of the segment ``a``-``b`` nearest ``point``."""
    line = b - a
    span = line.dot(line)
    if span == 0:
        return a
    along = min(max((point - a).dot(line) / span, 0.0), 1.0)
    return a + line * along


def _away(centre: Vec, point: Vec, radius: float, solid: Solid, fallback: Vec) -> Hit | None:
    offset = centre - point
    distance = offset.length
    if distance >= radius:
        return None
    normal = offset * (1 / distance) if distance else fallback
    return Hit(solid, normal, radius - distance)


def overlap(centre: Vec, radius: float, solid: Solid) -> Hit | None:
    """Return how a ball at ``centre`` overlaps ``solid``, or ``None`` if it doesn't."""
    if isinstance(solid, Post):
        offset = centre - solid.centre
        distance = offset.length
        reach = radius + solid.radius
        if distance >= reach:
            return None
        normal = offset * (1 / distance) if distance else Vec(0, -1)
        return Hit(solid, normal, reach - distance)
    if isinstance(solid, Wall):
        point = closest_on_wall(centre, solid.a, solid.b)
        fallback = (solid.b - solid.a).perpendicular().normalised()
        return _away(centre, point, radius, solid, fallback)
    inside_x = solid.left < centre.x < solid.right
    inside_y = solid.top < centre.y < solid.bottom
    if not (inside_x and inside_y):
        point = Vec(
            min(max(centre.x, solid.left), solid.right),
            min(max(centre.y, solid.top), solid.bottom),
        )
        return _away(centre, point, radius, solid, Vec(0, -1))
    # The centre is inside the box: out through the nearest side.
    sides = (
        (centre.x - solid.left, Vec(-1, 0)),
        (solid.right - centre.x, Vec(1, 0)),
        (centre.y - solid.top, Vec(0, -1)),
        (solid.bottom - centre.y, Vec(0, 1)),
    )
    gap, normal = min(sides, key=lambda side: side[0])
    return Hit(solid, normal, gap + radius)


def bounce(velocity: Vec, normal: Vec, restitution: float = 1.0, friction: float = 0.0) -> Vec:
    """Return ``velocity`` after bouncing off a surface facing ``normal``.

    Its speed into the surface is turned round and scaled by ``restitution``;
    ``friction`` takes that share off its speed along the surface. A ball
    already moving away isn't changed.
    """
    into = velocity.dot(normal)
    if into >= 0:
        return velocity
    straight = normal * into
    along = velocity - straight
    return along * (1 - friction) - straight * restitution


def pieces(velocity: Vec, radius: float) -> int:
    """Return how many pieces to move in so no piece is longer than half of ``radius``."""
    return max(1, math.ceil(velocity.length / (radius / 2))) if radius > 0 else 1


def push_out(ball: Ball, solids: Sequence[Solid]) -> list[Hit]:
    """Move ``ball`` out of whatever it overlaps, bouncing off each; return the hits."""
    found: list[Hit] = []
    for _ in range(MOST_PUSHES):
        hits = [h for s in solids if (h := overlap(ball.position, ball.radius, s)) is not None]
        if not hits:
            break
        deepest = max(hits, key=lambda h: h.depth)
        ball.position += deepest.normal * (deepest.depth + NUDGE)
        ball.velocity = bounce(ball.velocity, deepest.normal, deepest.solid.bounce)
        found.append(deepest)
    return found


def move(ball: Ball, solids: Iterable[Solid]) -> list[Hit]:
    """Move ``ball`` one step through ``solids``, bouncing; return what it hit (and keep it)."""
    solids = tuple(solids)
    ball.hits = []
    count = pieces(ball.velocity, ball.radius)
    for _ in range(count):
        ball.position += ball.velocity * (1 / count)  # after a bounce, the new way
        ball.hits.extend(push_out(ball, solids))
    return ball.hits
