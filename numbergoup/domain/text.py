"""Cleaning up text people type, and formatting dates and times."""

from __future__ import annotations

from datetime import date, datetime

from numbergoup.domain.constants import MAX_TITLE_LENGTH
from numbergoup.domain.errors import UserError


def clean_text(text: str, what: str = "Text", limit: int = MAX_TITLE_LENGTH) -> str:
    """Return ``text`` on one line, with surrounding and repeated whitespace removed.

    Raises:
        UserError: If nothing is left, or it is longer than ``limit`` characters.
    """
    cleaned = " ".join(text.split())
    if not cleaned:
        raise UserError(f"{what} can't be empty.")
    if len(cleaned) > limit:
        raise UserError(f"{what} is too long (the limit is {limit:,} characters).")
    return cleaned


def short_date(value: date) -> str:
    """Return a compact date such as ``Thu 26 Nov``."""
    return f"{value:%a} {value.day} {value:%b}"


def long_date(value: date) -> str:
    """Return a full date such as ``Thursday 26 November 2026``."""
    return f"{value:%A} {value.day} {value:%B %Y}"


def now_text() -> str:
    """Return the current local time as stored in the database."""
    return time_text(datetime.now())


def time_text(when: datetime) -> str:
    """Return ``when`` as times are stored in the database."""
    return when.isoformat(timespec="seconds")


def now_on(day: date) -> str:
    """Return the current local time on ``day`` (the app's today), as stored in the database."""
    return datetime.combine(day, datetime.now().time()).isoformat(timespec="seconds")
