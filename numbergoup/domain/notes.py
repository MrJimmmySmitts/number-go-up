"""Notes: their colours and cleaning up what's typed into one."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from numbergoup.domain.constants import MAX_BULLET_LENGTH, MAX_NOTE_BULLETS, MAX_TITLE_LENGTH
from numbergoup.domain.errors import UserError


class NoteColour(str, Enum):
    """The border colours a note can have."""

    BLUE = "blue"
    GREEN = "green"
    PINK = "pink"
    PURPLE = "purple"

    @property
    def label(self) -> str:
        """Return the name shown to the user."""
        return self.value.capitalize()

    def next(self) -> NoteColour:
        """Return the colour after this one, wrapping around."""
        members = list(NoteColour)
        return members[(members.index(self) + 1) % len(members)]


@dataclass(frozen=True)
class Note:
    """A post-it style note: an optional title and a list of bullets."""

    id: int
    title: str
    bullets: tuple[str, ...]
    colour: NoteColour
    created: datetime
    updated: datetime

    @property
    def heading(self) -> str:
        """Return the title, or the first bullet if there is no title."""
        return self.title or (self.bullets[0] if self.bullets else "Untitled note")


def clean_note(title: str, bullets: Iterable[str]) -> tuple[str, tuple[str, ...]]:
    """Tidy a note's title and bullets, dropping empty bullets.

    Raises:
        UserError: If the note is empty or too large.
    """
    clean_title = " ".join(title.split())
    if len(clean_title) > MAX_TITLE_LENGTH:
        raise UserError(f"A note title is limited to {MAX_TITLE_LENGTH} characters.")
    kept = tuple(" ".join(bullet.split()) for bullet in bullets if bullet.strip())
    if not clean_title and not kept:
        raise UserError("Write something in the note before saving it.")
    if len(kept) > MAX_NOTE_BULLETS:
        raise UserError(f"A note is limited to {MAX_NOTE_BULLETS} bullets.")
    if any(len(bullet) > MAX_BULLET_LENGTH for bullet in kept):
        raise UserError(f"A bullet is limited to {MAX_BULLET_LENGTH:,} characters.")
    return clean_title, kept
