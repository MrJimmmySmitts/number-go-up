"""2D vectors for the arcade games (no toolkit). ``y`` grows downwards, as on screen."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Vec:
    """A point or a direction."""

    x: float = 0.0
    y: float = 0.0

    def __add__(self, other: Vec) -> Vec:
        """Return the sum."""
        return Vec(self.x + other.x, self.y + other.y)

    def __sub__(self, other: Vec) -> Vec:
        """Return the difference."""
        return Vec(self.x - other.x, self.y - other.y)

    def __mul__(self, factor: float) -> Vec:
        """Return it scaled by ``factor``."""
        return Vec(self.x * factor, self.y * factor)

    __rmul__ = __mul__

    def __neg__(self) -> Vec:
        """Return it pointing the other way."""
        return Vec(-self.x, -self.y)

    def dot(self, other: Vec) -> float:
        """Return the dot product."""
        return self.x * other.x + self.y * other.y

    def cross(self, other: Vec) -> float:
        """Return the 2D cross product (positive if ``other`` is clockwise on screen)."""
        return self.x * other.y - self.y * other.x

    @property
    def length(self) -> float:
        """Return its length."""
        return math.hypot(self.x, self.y)

    def normalised(self) -> Vec:
        """Return it at length 1 (a zero vector stays zero)."""
        length = self.length
        return Vec(self.x / length, self.y / length) if length else Vec()

    def perpendicular(self) -> Vec:
        """Return it turned a quarter turn."""
        return Vec(-self.y, self.x)

    def rotated(self, radians: float) -> Vec:
        """Return it turned by ``radians``."""
        cos, sin = math.cos(radians), math.sin(radians)
        return Vec(self.x * cos - self.y * sin, self.x * sin + self.y * cos)

    def clamped(self, most: float) -> Vec:
        """Return it no longer than ``most``."""
        length = self.length
        return self * (most / length) if length > most else self
