"""How a game's units sit on a screen: a scale and an offset (no toolkit)."""

from __future__ import annotations

from dataclasses import dataclass

from numbergoup.games.arcade.vector import Vec


@dataclass(frozen=True)
class Fit:
    """A game's units on an area of pixels: kept in shape, scaled to fit and centred."""

    scale: float
    left: float
    top: float

    @classmethod
    def of(
        cls, width: float, height: float, area_width: float, area_height: float, margin: float
    ) -> Fit:
        """Return the fit of a ``width`` by ``height`` game into an area, ``margin`` round it."""
        room_x = max(area_width - 2 * margin, 1.0)
        room_y = max(area_height - 2 * margin, 1.0)
        scale = min(room_x / width, room_y / height)
        return cls(scale, (area_width - width * scale) / 2, (area_height - height * scale) / 2)

    def to_screen(self, x: float, y: float) -> tuple[float, float]:
        """Return where the game's point (``x``, ``y``) is, in pixels."""
        return self.left + x * self.scale, self.top + y * self.scale

    def to_game(self, x: float, y: float) -> Vec:
        """Return the game's point at the pixel (``x``, ``y``)."""
        return Vec((x - self.left) / self.scale, (y - self.top) / self.scale)
