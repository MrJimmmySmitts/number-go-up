"""Syncing by itself: on opening, on coming back to the app, and shortly after changes.

:class:`AutoSync` runs one sync at a time on its own thread. :meth:`AutoSync.soon`
waits a few seconds so a burst of changes goes in one sync; :meth:`AutoSync.now`
goes at once. Asking while a sync is running runs one more straight after it,
so nothing changed during a sync is left behind. It has no toolkit, so it's
tested on its own.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import Protocol

from numbergoup.sync.session import SyncResult

CHANGE_DELAY = 5.0  # seconds after the last change


class Timer(Protocol):
    """What :class:`AutoSync` needs from :class:`threading.Timer`."""

    def start(self) -> None:
        """Start counting down."""

    def cancel(self) -> None:
        """Stop counting down, if it hasn't gone off."""


TimerFactory = Callable[[float, Callable[[], None]], Timer]


def _thread_timer(seconds: float, work: Callable[[], None]) -> Timer:
    timer = threading.Timer(seconds, work)
    timer.daemon = True
    return timer


class AutoSync:
    """Runs ``sync`` when asked, never two at once."""

    def __init__(
        self,
        sync: Callable[[], SyncResult],
        *,
        done: Callable[[SyncResult, bool], None],
        failed: Callable[[Exception, bool], None],
        delay: float = CHANGE_DELAY,
        timer: TimerFactory = _thread_timer,
        start: Callable[[Callable[[], None]], None] | None = None,
        started: Callable[[bool], None] = lambda _asked: None,
    ) -> None:
        """Sync with ``sync``; report with ``done`` or ``failed``.

        Both get whether the user asked (``True``) or it ran by itself, so a
        sync that runs by itself can stay quiet when the computer isn't there.
        ``started`` hears each sync begin (whether it was asked for), on its thread.
        ``timer`` and ``start`` (which runs work on another thread) are for tests.
        """
        self._sync = sync
        self._done = done
        self._failed = failed
        self._started = started
        self._delay = delay
        self._timer_factory = timer
        self._start = start or _in_thread
        self._lock = threading.Lock()
        self._timer: Timer | None = None
        self._running = False
        self._again: bool | None = None  # another sync to run after this one (asked?)
        self._stopped = False

    @property
    def running(self) -> bool:
        """Return whether a sync is running."""
        return self._running

    def soon(self) -> None:
        """Sync a few seconds from now (starting the wait again if already waiting)."""
        with self._lock:
            if self._stopped:
                return
            if self._timer is not None:
                self._timer.cancel()
            self._timer = self._timer_factory(self._delay, self._from_timer)
            self._timer.start()

    def now(self, *, asked: bool = False) -> None:
        """Sync now (or straight after the one running). ``asked``: the user pressed Sync."""
        with self._lock:
            if self._stopped:
                return
            self._cancel_timer()
            if self._running:
                self._again = asked or bool(self._again)
                return
            self._running = True
        self._start(lambda: self._run(asked))

    def flush(self) -> None:
        """Sync now if changes are waiting (as when the app goes to the background)."""
        with self._lock:
            waiting = self._timer is not None
        if waiting:
            self.now()

    def stop(self) -> None:
        """Stop syncing by itself (the profile was locked); a running sync just finishes."""
        with self._lock:
            self._stopped = True
            self._cancel_timer()
            self._again = None

    def _cancel_timer(self) -> None:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None

    def _from_timer(self) -> None:
        with self._lock:
            self._timer = None
        self.now()

    def _run(self, asked: bool) -> None:
        while True:
            try:
                self._started(asked)
                result = self._sync()
            except Exception as error:  # noqa: BLE001 - reported, never raised on a worker
                if not self._stopped:
                    self._failed(error, asked)
            else:
                if not self._stopped:
                    self._done(result, asked)
            with self._lock:
                again, self._again = self._again, None
                if again is None or self._stopped:
                    self._running = False
                    return
            asked = again


def _in_thread(work: Callable[[], None]) -> None:
    threading.Thread(target=work, name="numbergoup-sync", daemon=True).start()
