"""Events: things of your own on the calendar, on a day and perhaps at a time.

An event's time is ``""`` (all day) or ``HH:MM`` on a 24-hour clock. What's
typed is tidied by :func:`clean_event`; the database checks the same shape, so
an event that arrives from another device in any other shape is refused there.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from numbergoup.domain.constants import MAX_TITLE_LENGTH
from numbergoup.domain.errors import UserError
from numbergoup.domain.text import clean_text

_TYPED_TIME = re.compile(r"(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm)?", re.IGNORECASE)
TIME_HINT = "Write the time as 9:30, 21:00 or 7pm, or leave it empty for all day."


@dataclass(frozen=True)
class Event:
    """Something on the calendar: a title on a day, at a time (``""`` for all day)."""

    id: int
    day: date
    time: str
    title: str

    @property
    def order(self) -> tuple[date, bool, str, str]:
        """Return a key that puts a day's all-day events first, then the rest by time."""
        return self.day, bool(self.time), self.time, self.title.casefold()


def clean_time(text: str) -> str:
    """Return a typed time as ``HH:MM`` (``""`` if nothing was typed).

    Takes ``9``, ``9:30``, ``09.30``, ``21:00``, ``7pm`` or ``7:15 am``.

    Raises:
        UserError: If it isn't a time.
    """
    typed = text.strip()
    if not typed:
        return ""
    match = _TYPED_TIME.fullmatch(typed)
    if match is None:
        raise UserError(TIME_HINT)
    hour, minute = int(match[1]), int(match[2] or 0)
    half = (match[3] or "").lower()
    if half:
        if not 1 <= hour <= 12:
            raise UserError(TIME_HINT)
        hour = hour % 12 + (12 if half == "pm" else 0)
    if hour > 23 or minute > 59:
        raise UserError(TIME_HINT)
    return f"{hour:02d}:{minute:02d}"


def clean_event(title: str, time: str) -> tuple[str, str]:
    """Tidy an event's title and time.

    Raises:
        UserError: If the title is empty or too long, or the time isn't one.
    """
    return clean_text(title, "An event", MAX_TITLE_LENGTH), clean_time(time)
