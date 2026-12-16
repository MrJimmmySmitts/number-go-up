"""When you get things done: early bird or night owl, the favourite hour, the busiest weekday.

Worked out from the times tasks were logged (each device's own clock). A night runs
past midnight: a task done before :data:`NIGHT_ENDS` counts as the night before's, so
the latest task can be at 1 am. An *early* task is before :data:`EARLY_ENDS`, a *late*
one from :data:`LATE_STARTS`; whichever there are more of, if they're at least
:data:`SHARE` of the tasks, names you.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, time

NIGHT_ENDS = 4
EARLY_ENDS = 8
LATE_STARTS = 21
SHARE = 0.25
NOON = 12
EARLY_BIRD = "Early bird"
NIGHT_OWL = "Night owl"
DAY_WALKER = "Day walker"
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


@dataclass(frozen=True)
class Hours:
    """When tasks get done."""

    tasks: int = 0
    kind: str = ""
    """:data:`EARLY_BIRD`, :data:`NIGHT_OWL` or :data:`DAY_WALKER` (``""``: no tasks yet)."""
    early: int = 0
    late: int = 0
    favourite_hour: int | None = None
    earliest: datetime | None = None
    """The task done earliest in its day (after the night before has ended)."""
    latest: datetime | None = None
    """The task done latest in its night."""
    busiest_weekday: str = ""


def _night_order(at: datetime) -> tuple[int, time]:
    """Return ``at``'s place in its day, the small hours after the evening."""
    return (1 if at.hour < NIGHT_ENDS else 0), at.time()


def hours_of(times: Iterable[datetime]) -> Hours:
    """Work out when tasks get done from the times they were logged."""
    times = list(times)
    if not times:
        return Hours()
    early = sum(NIGHT_ENDS <= at.hour < EARLY_ENDS for at in times)
    late = sum(at.hour >= LATE_STARTS or at.hour < NIGHT_ENDS for at in times)
    kind = DAY_WALKER
    if max(early, late) >= SHARE * len(times) and early != late:
        kind = EARLY_BIRD if early > late else NIGHT_OWL
    hours = Counter(at.hour for at in times)
    days = Counter(at.weekday() for at in times)
    return Hours(
        tasks=len(times),
        kind=kind,
        early=early,
        late=late,
        favourite_hour=min(hours, key=lambda hour: (-hours[hour], hour)),
        earliest=min(times, key=lambda at: (_night_order(at), at)),
        latest=max(times, key=lambda at: (_night_order(at), at)),
        busiest_weekday=WEEKDAYS[min(days, key=lambda day: (-days[day], day))],
    )


def hour_text(hour: int) -> str:
    """Return an hour as it's said: ``midnight``, ``9 am``, ``noon``, ``7 pm``."""
    if hour == 0:
        return "midnight"
    if hour == NOON:
        return "noon"
    return f"{hour % NOON} {'am' if hour < NOON else 'pm'}"
