"""The combo: tasks finished close together climb a scale, one step each.

Each task finished within :data:`COMBO_WINDOW` of the last goes one step higher,
so a run of tasks plays as a rising tune; a quiet spell starts it again from the
bottom. Undoing a task takes its step back. The combo belongs to one window or
phone app and isn't saved: it's about the next few minutes, not a record.
"""

from __future__ import annotations

from datetime import datetime, timedelta

COMBO_WINDOW = timedelta(minutes=3)
"""How soon after the last task the next one must come to keep the combo going."""


class Combo:
    """How far up the scale the run of tasks has climbed."""

    def __init__(self, steps: int, window: timedelta = COMBO_WINDOW) -> None:
        """Climb at most ``steps`` steps (then stay at the top) within ``window`` of each."""
        self._top = max(steps - 1, 0)
        self._window = window
        self._step = -1
        self._last: datetime | None = None

    def hit(self, now: datetime) -> int:
        """Count a task finished at ``now``; return its step (0 starts a new run)."""
        if self._last is not None and timedelta(0) <= now - self._last <= self._window:
            self._step = min(self._step + 1, self._top)
        else:
            self._step = 0
        self._last = now
        return self._step

    def take_back(self) -> None:
        """Take back the last step, as when a task is undone."""
        self._step = max(self._step - 1, -1)

    @property
    def length(self) -> int:
        """Return how many tasks are in the run now (0 before any)."""
        return self._step + 1
