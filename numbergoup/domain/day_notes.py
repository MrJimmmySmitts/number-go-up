"""Day notes: bullets written on a calendar day, apart from the journal.

The journal records what happened; a day note is for the calendar, so it can be
on any day, today or months ahead ("bring the forms", "book the vet"). A day's
notes keep the order they were written in.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from numbergoup.domain.text import clean_text

MAX_DAY_NOTE_LENGTH = 200


@dataclass(frozen=True)
class DayNote:
    """A bullet on a calendar day, at a place among that day's notes."""

    id: int
    day: date
    text: str
    position: float


def clean_day_note(text: str) -> str:
    """Tidy a day note's text.

    Raises:
        UserError: If it's empty or too long.
    """
    return clean_text(text, "A note", MAX_DAY_NOTE_LENGTH)
