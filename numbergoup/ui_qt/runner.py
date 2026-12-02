"""Running database work on the Qt thread for code on another thread (the sync server).

The profile's database and its listeners (which redraw widgets) belong to the
UI thread. :class:`UiRunner` hands work over to it and waits for the result.
Once closed, waiting work is dropped and anything new is refused, so closing
the window never waits on a thread that's waiting on the window.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import Any, TypeVar

from PySide6.QtCore import QObject, Qt, QThread, Signal

T = TypeVar("T")
_WAIT_STEP = 0.1


class RunnerClosedError(Exception):
    """The window closed, so the work wasn't done."""


class _Job:
    """One piece of work and how it turned out."""

    def __init__(self, work: Callable[[], Any]) -> None:
        self.work = work
        self.done = threading.Event()
        self.result: Any = None
        self.error: BaseException | None = None
        self._lock = threading.Lock()
        self._state = "waiting"  # then "running" or "dropped"

    def start(self) -> bool:
        with self._lock:
            if self._state != "waiting":
                return False
            self._state = "running"
            return True

    def drop(self) -> bool:
        """Give up on it; return ``False`` if it's already running (so wait for it)."""
        with self._lock:
            if self._state == "waiting":
                self._state = "dropped"
                return True
            return False


class UiRunner(QObject):
    """Runs work on the thread this object lives on (the UI thread)."""

    _post = Signal(object)

    def __init__(self, parent: QObject | None = None) -> None:
        """Make a runner for the current thread."""
        super().__init__(parent)
        self._closed = threading.Event()
        self._post.connect(self._run_job, Qt.ConnectionType.QueuedConnection)

    def __call__(self, work: Callable[[], T]) -> T:
        """Run ``work`` on the UI thread and return its result (or raise its error)."""
        if self._closed.is_set():
            raise RunnerClosedError("The window has closed.")
        if QThread.currentThread() is self.thread():
            return work()
        job = _Job(work)
        self._post.emit(job)
        while not job.done.wait(_WAIT_STEP):
            if self._closed.is_set() and job.drop():
                raise RunnerClosedError("The window has closed.")
        if job.error is not None:
            raise job.error
        return job.result  # type: ignore[no-any-return]

    def close(self) -> None:
        """Refuse new work and drop work that hasn't started."""
        self._closed.set()

    def _run_job(self, job: _Job) -> None:
        if self._closed.is_set() or not job.start():
            return
        try:
            job.result = job.work()
        except BaseException as error:  # noqa: BLE001 - handed back to the waiting thread
            job.error = error
        finally:
            job.done.set()
