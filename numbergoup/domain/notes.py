"""Notes: their colours, their bullets' levels, and cleaning up what's typed into one.

A bullet can sit under the one above it, up to :data:`MAX_NOTE_LEVEL` levels deep. The
level travels inside the bullet's stored text as that many leading tabs
(:func:`stored_bullet`), so the notes table and the sync messages are unchanged: typed
text never holds a tab (cleaning turns every run of whitespace into one space), and a
version from before levels shows the text, and keeps it if it saves the note again.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from numbergoup.domain.constants import (
    MAX_BULLET_LENGTH,
    MAX_NOTE_BULLETS,
    MAX_NOTE_LEVEL,
    MAX_TITLE_LENGTH,
)
from numbergoup.domain.errors import UserError

BULLET_DOTS = ("•", "◦", "▪", "◦")
"""The dot shown before a bullet at each level, top first."""


def bullet_line(level: int, text: str, indent: str = "   ") -> str:
    """Return a bullet as one line of text: ``indent`` for each level, its dot, its text."""
    return f"{indent * level}{BULLET_DOTS[level % len(BULLET_DOTS)]}  {text}"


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
    """A post-it style note: an optional title and a list of bullets.

    ``levels`` holds how far each bullet is indented (0 for a top bullet), one for each
    of ``bullets``; one left out is 0.
    """

    id: int
    title: str
    bullets: tuple[str, ...]
    colour: NoteColour
    updated: datetime
    levels: tuple[int, ...] = ()

    @property
    def heading(self) -> str:
        """Return the title, or the first bullet if there is no title."""
        return self.title or (self.bullets[0] if self.bullets else "Untitled note")

    def outline(self) -> tuple[tuple[int, str], ...]:
        """Return each bullet with its level, in order."""
        padded = (*self.levels, *(0,) * (len(self.bullets) - len(self.levels)))
        return tuple(zip(padded, self.bullets, strict=False))

    def body(self) -> tuple[tuple[int, str], ...]:
        """Return the bullets under the heading (an untitled note's first one heads it)."""
        outline = self.outline()
        return outline if self.title else outline[1:]


def tidy_levels(levels: Iterable[int]) -> tuple[int, ...]:
    """Keep levels possible: the first at 0, none past :data:`MAX_NOTE_LEVEL`.

    No bullet may be more than one level deeper than the bullet above it.
    """
    tidied: list[int] = []
    for level in levels:
        deepest = min(tidied[-1] + 1, MAX_NOTE_LEVEL) if tidied else 0
        tidied.append(max(0, min(level, deepest)))
    return tuple(tidied)


def stored_bullet(level: int, text: str) -> str:
    """Return a bullet as it's stored: its text after one tab for each level."""
    return "\t" * level + text


def read_bullet(stored: str) -> tuple[int, str]:
    """Return the level and text of a stored bullet (any depth past the deepest is cut)."""
    text = stored.lstrip("\t")
    return min(len(stored) - len(text), MAX_NOTE_LEVEL), text


def clean_note(
    title: str, bullets: Iterable[str], levels: Iterable[int] = ()
) -> tuple[str, tuple[str, ...], tuple[int, ...]]:
    """Tidy a note's title, bullets and their levels, dropping empty bullets.

    A bullet's level is the one at its place in ``levels`` (0 past its end); the levels
    left are tidied by :func:`tidy_levels`, so a bullet under a dropped one moves up.

    Raises:
        UserError: If the note is empty or too large.
    """
    clean_title = " ".join(title.split())
    if len(clean_title) > MAX_TITLE_LENGTH:
        raise UserError(f"A note title is limited to {MAX_TITLE_LENGTH} characters.")
    pairs = [
        (level, " ".join(bullet.split()))
        for bullet, level in _with_levels(bullets, levels)
        if bullet.strip()
    ]
    kept = tuple(text for _, text in pairs)
    if not clean_title and not kept:
        raise UserError("Write something in the note before saving it.")
    if len(kept) > MAX_NOTE_BULLETS:
        raise UserError(f"A note is limited to {MAX_NOTE_BULLETS} bullets.")
    if any(len(bullet) > MAX_BULLET_LENGTH for bullet in kept):
        raise UserError(f"A bullet is limited to {MAX_BULLET_LENGTH:,} characters.")
    return clean_title, kept, tidy_levels(level for level, _ in pairs)


def _with_levels(bullets: Iterable[str], levels: Iterable[int]) -> Iterable[tuple[str, int]]:
    level_list = iter(levels)
    for bullet in bullets:
        yield bullet, next(level_list, 0)
