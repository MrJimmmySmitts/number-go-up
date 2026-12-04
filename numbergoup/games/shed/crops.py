"""What grows in the Garden Shed, and the three nutrients its soil holds."""

from __future__ import annotations

from enum import Enum


class Nutrient(Enum):
    """One of the soil's three major nutrients: (key, name, letter)."""

    NITROGEN = ("n", "nitrogen", "N")
    PHOSPHORUS = ("p", "phosphorus", "P")
    POTASSIUM = ("k", "potassium", "K")

    def __init__(self, key: str, label: str, letter: str) -> None:
        """Unpack the member's value into named attributes."""
        self.key = key
        self.label = label
        self.letter = letter

    @classmethod
    def from_key(cls, key: object) -> Nutrient | None:
        """Return the nutrient stored as ``key`` (``None`` if there's none)."""
        return next((nutrient for nutrient in cls if nutrient.key == key), None)


class Crop(Enum):
    """A crop: (key, name, hours to ripen at full health, how much of each nutrient it uses).

    Each takes most of one nutrient over a full growth, so a second crop in the
    same soil needs that nutrient fed back.
    """

    LETTUCE = ("lettuce", "Lettuce", 4.0, (0.8, 0.2, 0.3))
    CARROT = ("carrot", "Carrot", 6.0, (0.3, 0.8, 0.3))
    TOMATO = ("tomato", "Tomato", 8.0, (0.3, 0.3, 0.8))

    def __init__(
        self, key: str, label: str, hours: float, uses: tuple[float, float, float]
    ) -> None:
        """Unpack the member's value into named attributes."""
        self.key = key
        self.label = label
        self.hours = hours
        self.uses = dict(zip(Nutrient, uses, strict=True))

    @property
    def hungriest(self) -> Nutrient:
        """Return the nutrient it uses most of."""
        return max(self.uses, key=lambda nutrient: self.uses[nutrient])

    @classmethod
    def from_key(cls, key: object) -> Crop | None:
        """Return the crop stored as ``key`` (``None`` if there's none)."""
        return next((crop for crop in cls if crop.key == key), None)
