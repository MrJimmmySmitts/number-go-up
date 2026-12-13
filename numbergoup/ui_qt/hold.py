"""Press-and-hold to complete a task (Qt): what can be held, and the controller running it."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Protocol

from PySide6.QtCore import QObject, QTimer
from shiboken6 import isValid

from numbergoup.domain.tasks import Task, TaskState
from numbergoup.sound import SoundPlayer
from numbergoup.ui_qt.widgets.hold_orb import HoldOrb

TICK_MS = 12


class HoldTarget(Protocol):
    """Anything that can be held to complete a task: a card, or a mini-window row."""

    task: Task
    state: TaskState
    orb: HoldOrb
    locked: str | None
    late: str | None
    """When set, it was missed (``was due Monday``): completing it asks first."""

    @property
    def done(self) -> bool:
        """Return whether the task is done today."""
        ...


class HoldController(QObject):
    """Charges the held task's ring and completes it when full; one hold at a time."""

    def __init__(
        self,
        parent: QObject,
        sounds: SoundPlayer,
        say: Callable[..., None],
        complete: Callable[[HoldTarget], None],
    ) -> None:
        """``complete`` is called with the target once its ring is full."""
        super().__init__(parent)
        self._sounds = sounds
        self._say = say
        self._complete = complete
        self._target: HoldTarget | None = None
        self._started = 0.0
        self._duration_ms = 1
        self._timer = QTimer(self)  # owned by the controller: stops when it's deleted
        self._timer.setInterval(TICK_MS)
        self._timer.timeout.connect(self._tick)

    @property
    def target(self) -> HoldTarget | None:
        """Return what's being held, if anything."""
        return self._target

    def begin(self, target: HoldTarget) -> None:
        """Start charging ``target``; it completes if held until the ring is full."""
        if self._target is not None:
            return
        if target.locked:
            self._say(f"{target.task.title} {target.locked}.")
            return
        if target.done:
            self._say("Already done today. Records lists it, with undo.")
            return
        rarity = target.task.rarity
        self._target = target
        self._started = time.monotonic()
        self._duration_ms = rarity.hold_ms
        self._sounds.play(f"charge_{rarity.value}")
        self._timer.start()
        self._tick()

    def end(self, target: HoldTarget, *, quiet: bool = False) -> None:
        """Let go of ``target``: cancel the charge if it was too soon."""
        if self.cancel(target) and not quiet:
            self._say("Keep holding until the ring fills to complete it.", seconds=3)

    def cancel(self, target: HoldTarget) -> bool:
        """Stop charging ``target`` (let go too soon). Returns whether it was charging."""
        if self._target is None or self._target is not target:
            return False
        self._stop()
        if isValid(target.orb):
            target.orb.reset()
        return True

    def cancel_all(self) -> None:
        """Stop any hold in progress (the window is closing)."""
        if self._target is not None:
            self._stop()

    def _stop(self) -> None:
        self._target = None
        self._timer.stop()
        self._sounds.stop()

    def _tick(self) -> None:
        target = self._target
        if target is None:
            return
        if not isValid(target.orb):  # the card was rebuilt mid-hold
            self._stop()
            return
        progress = (time.monotonic() - self._started) * 1000 / self._duration_ms
        target.orb.set_progress(progress)
        if progress >= 1:
            self._target = None
            self._timer.stop()
            target.orb.set_done()
            self._complete(target)
