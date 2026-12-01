"""Press-and-hold to complete a task: the hold in progress and what can be held."""

from __future__ import annotations

from dataclasses import dataclass

from numbergoup.domain.tasks import Task, TaskState
from numbergoup.ui.widgets.hold_orb import HoldOrb


@dataclass
class Hold:
    """A press-and-hold in progress on a task."""

    target: HoldTarget
    started: float
    duration_ms: int
    job: str | None = None


class HoldTarget:
    """Anything that can be held to complete a task: a card or a mini-window row."""

    task: Task
    state: TaskState
    orb: HoldOrb
    locked: str | None = None

    @property
    def done(self) -> bool:
        """Return whether the task has been logged today."""
        return self.state.done_today or self.orb.done
