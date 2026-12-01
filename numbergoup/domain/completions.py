"""A task done on a day: which task, when, and the XP it earned."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from numbergoup.domain.tasks import Task


@dataclass(frozen=True)
class Completion:
    """One task logged on a day."""

    task: Task
    logged_at: datetime
    xp: int
