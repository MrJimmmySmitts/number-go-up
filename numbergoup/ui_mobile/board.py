"""The phone's Adventurer's Board, as plain data (no toolkit): its views, the week, the challenges.

The board has the desktop's three views (:data:`~numbergoup.square.stored.BOARD_VIEWS`),
shown as Daily, Weekly and Challenges. Daily is today's duties and daily tasks (from
:class:`~numbergoup.ui_mobile.today.Today`); this module reads the other two from a
:class:`Book`: the week's duties not yet done, marked as the desktop marks them, and
the day's challenges, the same set as the desktop's.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from numbergoup.domain.schedule import WEEKDAY_NAMES
from numbergoup.service.book import Book
from numbergoup.square.stored import BOARD_VIEWS
from numbergoup.ui_mobile.today import TodayTask, item_of

DAILY, WEEKLY, CHALLENGES = BOARD_VIEWS
VIEW_NAMES = dict(zip(BOARD_VIEWS, ("Daily", "Weekly", "Challenges"), strict=True))
VIEW_SETTING = "phone.board.view"
"""The phone's own view, so the desktop's boards keep theirs (settings stay on their device)."""


def view_or_daily(stored: object) -> str:
    """Return ``stored`` if it names a view, else Daily (a stored setting is checked)."""
    return stored if isinstance(stored, str) and stored in BOARD_VIEWS else DAILY


@dataclass(frozen=True)
class WeekDuty:
    """One of the week's duties not yet done, marked as on the desktop."""

    task: TodayTask
    badge: str
    """``TODAY``, its day (``THU``), or ``MISSED MON``, as on the desktop."""
    due: str
    """Empty when it's due today; else why it can't be done now (``is due Thursday``)."""


@dataclass(frozen=True)
class Board:
    """The Weekly and Challenges views."""

    week: list[WeekDuty]
    any_duties: bool
    """Whether the profile has weekly duties at all (else Weekly says how to add one)."""
    challenges: list[TodayTask]
    """Today's challenges not yet done."""


def duty_marks(day: date, today: date) -> tuple[str, str]:
    """Return a duty's badge and, unless it's due ``today``, why it can't be done now."""
    name = WEEKDAY_NAMES[day.weekday()].upper()
    if day == today:
        return "TODAY", ""
    if day > today:
        return name, f"is due {day:%A}"
    return f"MISSED {name}", f"was due {day:%A}"


def board_of(book: Book) -> Board:
    """Read the board's Weekly and Challenges views from ``book``."""
    today = book.today()
    duties = book.tasks.weekly_duties()
    week = [
        WeekDuty(item_of(duty.state, False), *duty_marks(duty.day, today))
        for duty in duties
        if not duty.done
    ]
    challenges = [item_of(s, False) for s in book.challenges.today() if not s.done_today]
    return Board(week, bool(duties), challenges)
