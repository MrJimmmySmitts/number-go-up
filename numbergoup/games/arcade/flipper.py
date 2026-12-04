"""A pinball flipper: a rounded bar turning about a pivot, that hits the ball (no toolkit).

A :class:`Flipper` is a capsule (a segment with a radius) from its pivot to its
tip. Held, it swings up quickly to its stop; let go, it falls back to rest. Its
angle is measured as on screen (``y`` down): 0 points straight out to the side
it reaches towards (``side`` 1 reaches right, -1 left) and positive angles
point downwards.

What makes it feel right is that it isn't a still wall: the point of the bar
that meets the ball is moving (faster the further out it is, so the tip hits
hardest), and the ball bounces off it relative to that motion
(:meth:`Flipper.strike`). The game turns it in the same small pieces it moves
the ball in (:meth:`Flipper.pieces`), so a fast swing can't pass through it.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from numbergoup.games.arcade.collide import NUDGE, Ball, closest_on_wall
from numbergoup.games.arcade.vector import Vec


@dataclass
class Flipper:
    """One flipper, at rest to begin with."""

    pivot: Vec
    length: float
    radius: float
    side: int  # 1 reaches right of the pivot, -1 left
    rest: float  # the angle it falls back to (radians; positive is downwards)
    up: float  # the angle it swings up to
    swing: float  # how fast it swings up, radians a second
    fall: float  # how fast it falls back
    restitution: float = 0.5
    angle: float = field(init=False)
    turning: float = field(init=False, default=0.0)  # radians a second now (negative: up)
    held: bool = field(init=False, default=False)

    def __post_init__(self) -> None:
        """Start at rest."""
        self.angle = self.rest

    def direction(self, angle: float | None = None) -> Vec:
        """Return the way from the pivot to the tip (length 1)."""
        turned = self.angle if angle is None else angle
        return Vec(self.side * math.cos(turned), math.sin(turned))

    @property
    def tip(self) -> Vec:
        """Return the middle of its tip."""
        return self.pivot + self.direction() * self.length

    @property
    def raised(self) -> bool:
        """Return whether it's all the way up."""
        return self.angle <= self.up

    def pieces(self, seconds: float) -> int:
        """Return how many pieces a turn of ``seconds`` needs (the tip moving half its radius)."""
        speed = max(self.swing, self.fall) if self._moving() else 0.0
        travel = speed * seconds * self.length
        return max(1, math.ceil(travel / (self.radius / 2))) if travel else 1

    def _moving(self) -> bool:
        target = self.up if self.held else self.rest
        return self.angle != target

    def turn(self, seconds: float) -> None:
        """Swing up (held) or fall back (let go) for ``seconds``, stopping at the stops."""
        if self.held:
            self.turning = -self.swing if self.angle > self.up else 0.0
            self.angle = max(self.up, self.angle - self.swing * seconds)
        else:
            self.turning = self.fall if self.angle < self.rest else 0.0
            self.angle = min(self.rest, self.angle + self.fall * seconds)

    def surface(self, point: Vec) -> Vec:
        """Return how fast the bar is moving at ``point`` (units a second)."""
        reach = (point - self.pivot).length
        sideways = Vec(-self.side * math.sin(self.angle), math.cos(self.angle))
        return sideways * (self.turning * reach)

    def strike(self, ball: Ball, step: float) -> bool:
        """Push ``ball`` out of the bar and bounce it off the moving surface; return if it touched.

        ``ball.velocity`` is in units a step (``step`` seconds long).
        """
        point = closest_on_wall(ball.position, self.pivot, self.tip)
        offset = ball.position - point
        distance = offset.length
        reach = ball.radius + self.radius
        if distance >= reach:
            return False
        normal = offset * (1 / distance) if distance else Vec(0, -1)
        ball.position = point + normal * (reach + NUDGE)
        moving = self.surface(point) * step
        relative = ball.velocity - moving
        into = relative.dot(normal)
        if into < 0:
            relative = relative - normal * ((1 + self.restitution) * into)
            ball.velocity = relative + moving
        return True
