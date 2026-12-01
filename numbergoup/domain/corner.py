"""Which screen corner the mini window sits in."""

from __future__ import annotations

from enum import Enum


class Corner(str, Enum):
    """Where the mini window sits on screen."""

    FREE = "free"
    TOP_RIGHT = "top_right"
    BOTTOM_RIGHT = "bottom_right"
    BOTTOM_LEFT = "bottom_left"
    TOP_LEFT = "top_left"

    @property
    def label(self) -> str:
        """Return the name shown to the user."""
        return "Anywhere" if self is Corner.FREE else self.value.replace("_", " ").capitalize()

    def next(self) -> Corner:
        """Return the corner after this one, wrapping around."""
        members = list(Corner)
        return members[(members.index(self) + 1) % len(members)]
