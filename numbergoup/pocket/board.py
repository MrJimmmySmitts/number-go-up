"""The phone's Bounty Board, as plain data (no toolkit): its lists, the week, the challenges.

The phone stacks the desktop's columns: the Main Quest or the challenges (two
sides, :data:`SIDES`), then a list of Dailies, Weeklies, Monthlies or Yearlies
(:data:`LISTS`). The dailies are today's duties and daily tasks (from
:class:`~numbergoup.pocket.today.Today`); this module reads the rest from a
:class:`Book`: the week's, month's and year's duties not yet done, marked as the
desktop marks them, and the day's challenges, the same set as the desktop's. The
mini window shows the lists and the challenges as views (:data:`VIEWS`).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from numbergoup.domain.dated import MONTH_NAMES
from numbergoup.domain.schedule import WEEKDAY_NAMES
from numbergoup.domain.tasks import DutyState
from numbergoup.pocket.today import TodayTask, item_of
from numbergoup.service.book import Book
from numbergoup.square.stored import BOARD_VIEWS

DAILY, WEEKLY, CHALLENGES = BOARD_VIEWS
MONTHLY, YEARLY = "monthly", "yearly"
VIEWS = (DAILY, WEEKLY, MONTHLY, YEARLY, CHALLENGES)
VIEW_NAMES = dict(zip(VIEWS, ("Daily", "Weekly", "Monthly", "Yearly", "Challenges"), strict=True))
VIEW_SETTING = "phone.board.view"
"""The phone's own list, so the desktop keeps its own (settings stay on their device)."""
LISTS = (DAILY, WEEKLY, MONTHLY, YEARLY)
LIST_NAMES = {DAILY: "Dailies", WEEKLY: "Weeklies", MONTHLY: "Monthlies", YEARLY: "Yearlies"}
QUEST = "quest"
SIDES = (QUEST, CHALLENGES)
SIDE_NAMES = {QUEST: "Quest", CHALLENGES: "Challenges"}
SIDE_SETTING = "phone.board.side"
"""What the phone shows above the list while there's a Main Quest: it, or the challenges."""


def view_or_daily(stored: object) -> str:
    """Return ``stored`` if it names a view, else Daily (a stored setting is checked)."""
    return stored if isinstance(stored, str) and stored in VIEWS else DAILY


def list_or_daily(stored: object) -> str:
    """Return ``stored`` if it names a list, else Dailies (the old Challenges view too)."""
    return stored if isinstance(stored, str) and stored in LISTS else DAILY


def side_or_quest(stored: object) -> str:
    """Return ``stored`` if it names a side, else the Main Quest."""
    return stored if isinstance(stored, str) and stored in SIDES else QUEST


@dataclass(frozen=True)
class WeekDuty:
    """One of the week's (or month's, or year's) duties not yet done, marked as on the desktop."""

    task: TodayTask
    badge: str
    """``TODAY``, its day (``THU``, ``15 DEC``), or ``MISSED MON``, as on the desktop."""
    due: str
    """Empty when it can be done now; else why not yet (``is due Thursday``)."""
    late: str = ""
    """When it was missed, the day it was due (``was due Monday``): it can be done late."""


@dataclass(frozen=True)
class Board:
    """The Weeklies, Monthlies and Yearlies, and the challenges."""

    week: list[WeekDuty]
    any_duties: bool
    """Whether the profile has weekly duties at all (else Weekly says how to add one)."""
    challenges: list[TodayTask]
    """Today's challenges not yet done."""
    month: list[WeekDuty] = field(default_factory=list)
    any_monthly: bool = False
    year: list[WeekDuty] = field(default_factory=list)
    any_yearly: bool = False

    def duties(self, key: str) -> tuple[list[WeekDuty], bool]:
        """Return list ``key``'s duties not yet done, and whether it has any at all."""
        if key == MONTHLY:
            return self.month, self.any_monthly
        if key == YEARLY:
            return self.year, self.any_yearly
        return self.week, self.any_duties


def duty_marks(day: date, today: date, *, dated: bool = False) -> tuple[str, str, str]:
    """Return a duty's badge, why it can't be done yet (if it's due later), and if it's late.

    A duty due today has neither; one due later can't be done yet; one missed
    earlier can be done late, after a warning. A weekly duty is named by its
    weekday (``THU``), a ``dated`` one (monthly or yearly) by its date (``15 DEC``).
    """
    if dated:
        name = f"{day.day} {MONTH_NAMES[day.month - 1].upper()}"
        spoken = f"{day.day} {day:%B}"
    else:
        name, spoken = WEEKDAY_NAMES[day.weekday()].upper(), f"{day:%A}"
    if day == today:
        return "TODAY", "", ""
    if day > today:
        return name, f"is due {spoken}", ""
    return f"MISSED {name}", "", f"was due {spoken}"


def _marked(duties: list[DutyState], today: date, *, dated: bool) -> list[WeekDuty]:
    """Return the ``duties`` not yet done, marked."""
    return [
        WeekDuty(item_of(duty.state, False), *duty_marks(duty.day, today, dated=dated))
        for duty in duties
        if not duty.done
    ]


def board_of(book: Book) -> Board:
    """Read the board's Weeklies, Monthlies, Yearlies and challenges from ``book``."""
    today = book.today()
    duties = book.tasks.weekly_duties()
    monthly = book.tasks.monthly_tasks()
    yearly = book.tasks.yearly_tasks()
    challenges = [item_of(s, False) for s in book.challenges.today() if not s.done_today]
    return Board(
        week=_marked(duties, today, dated=False),
        any_duties=bool(duties),
        challenges=challenges,
        month=_marked(monthly, today, dated=True),
        any_monthly=bool(monthly),
        year=_marked(yearly, today, dated=True),
        any_yearly=bool(yearly),
    )
