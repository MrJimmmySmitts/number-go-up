"""The phone's Bounty Board, as plain data (no toolkit): its lists, the week, the challenges.

The phone stacks the desktop's columns: the Main Quest or the challenges (two
sides, :data:`SIDES`), then a list of Dailies or Weeklies (:data:`LISTS`). The
dailies are today's duties and daily tasks (from
:class:`~numbergoup.pocket.today.Today`); this module reads the rest from a
:class:`Book`: the week's duties not yet done, marked as the desktop marks them,
and the day's challenges, the same set as the desktop's. The mini window still
shows the older three views (:data:`~numbergoup.square.stored.BOARD_VIEWS`).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from numbergoup.domain.schedule import WEEKDAY_NAMES
from numbergoup.pocket.today import TodayTask, item_of
from numbergoup.service.book import Book
from numbergoup.square.stored import BOARD_VIEWS

DAILY, WEEKLY, CHALLENGES = BOARD_VIEWS
VIEW_NAMES = dict(zip(BOARD_VIEWS, ("Daily", "Weekly", "Challenges"), strict=True))
VIEW_SETTING = "phone.board.view"
"""The phone's own list, so the desktop keeps its own (settings stay on their device)."""
LISTS = (DAILY, WEEKLY)
LIST_NAMES = {DAILY: "Dailies", WEEKLY: "Weeklies"}
QUEST = "quest"
SIDES = (QUEST, CHALLENGES)
SIDE_NAMES = {QUEST: "Quest", CHALLENGES: "Challenges"}
SIDE_SETTING = "phone.board.side"
"""What the phone shows above the list while there's a Main Quest: it, or the challenges."""


def view_or_daily(stored: object) -> str:
    """Return ``stored`` if it names a view, else Daily (a stored setting is checked)."""
    return stored if isinstance(stored, str) and stored in BOARD_VIEWS else DAILY


def list_or_daily(stored: object) -> str:
    """Return ``stored`` if it names a list, else Dailies (the old Challenges view too)."""
    return stored if isinstance(stored, str) and stored in LISTS else DAILY


def side_or_quest(stored: object) -> str:
    """Return ``stored`` if it names a side, else the Main Quest."""
    return stored if isinstance(stored, str) and stored in SIDES else QUEST


@dataclass(frozen=True)
class WeekDuty:
    """One of the week's duties not yet done, marked as on the desktop."""

    task: TodayTask
    badge: str
    """``TODAY``, its day (``THU``), or ``MISSED MON``, as on the desktop."""
    due: str
    """Empty when it can be done now; else why not yet (``is due Thursday``)."""
    late: str = ""
    """When it was missed, the day it was due (``was due Monday``): it can be done late."""


@dataclass(frozen=True)
class Board:
    """The Weeklies and the challenges."""

    week: list[WeekDuty]
    any_duties: bool
    """Whether the profile has weekly duties at all (else Weekly says how to add one)."""
    challenges: list[TodayTask]
    """Today's challenges not yet done."""


def duty_marks(day: date, today: date) -> tuple[str, str, str]:
    """Return a duty's badge, why it can't be done yet (if it's due later), and if it's late.

    A duty due today has neither; one due later this week can't be done yet; one
    missed earlier in the week can be done late, after a warning.
    """
    name = WEEKDAY_NAMES[day.weekday()].upper()
    if day == today:
        return "TODAY", "", ""
    if day > today:
        return name, f"is due {day:%A}", ""
    return f"MISSED {name}", "", f"was due {day:%A}"


def board_of(book: Book) -> Board:
    """Read the board's Weeklies and challenges from ``book``."""
    today = book.today()
    duties = book.tasks.weekly_duties()
    week = [
        WeekDuty(item_of(duty.state, False), *duty_marks(duty.day, today))
        for duty in duties
        if not duty.done
    ]
    challenges = [item_of(s, False) for s in book.challenges.today() if not s.done_today]
    return Board(week, bool(duties), challenges)
