"""Counting what's done in the app on the phone: taps, screens and minutes.

Every tap on a control reaches the app as one of Flet's events, all through the page's
session, so :class:`PhoneCounter` counts them there, as they pass (only that one came,
never what was tapped). Keys aren't counted on the phone: the on-screen keyboard's
presses never reach the app. Each minute the app is in front counts a minute and saves
the counts (on its own thread, so a tap never waits for the database); the book saves
the rest before a sync and as it closes. A count that reaches a milestone is announced,
and so is a secret found, after the tap whose change found it (or within the minute).
"""

from __future__ import annotations

import contextlib
import sqlite3
import threading
from collections.abc import Awaitable, Callable
from typing import Any

import flet as ft

from numbergoup.domain.progress import Outcome
from numbergoup.domain.usage import CLICKS, MINUTES
from numbergoup.ui_mobile.companion import Companion

MINUTE_SECONDS = 60.0
TAPS = frozenset({"click", "tap", "long_press", "select", "long_press_start"})
"""Flet's event names (without ``on_``) that are a tap."""

Dispatch = Callable[[int, str, Any], Awaitable[None]]


class PhoneCounter:
    """Counts taps, screens and minutes into the open profile."""

    def __init__(self, companion: Companion, announce: Callable[[Outcome], object]) -> None:
        """Count into ``companion``'s open profile; ``announce`` shows a milestone."""
        self._companion = companion
        self._announce = announce
        self._timer: threading.Timer | None = None
        self.in_front = True

    def watch(self, page: ft.Page) -> None:
        """Count the taps that reach ``page``.

        Flet has no hook for every event, so the session's dispatch is wrapped, on this
        page's session only: the event still goes on exactly as it came.
        """
        session = getattr(page, "session", None)
        passing: Dispatch | None = getattr(session, "dispatch_event", None)
        if session is None or passing is None:
            return

        async def counted(control_id: int, name: str, data: Any) -> None:
            if name in TAPS:
                self.count(CLICKS)
            await passing(control_id, name, data)
            self.announce_found()  # a secret the tap's change found

        session.dispatch_event = counted

    def count(self, counter: str) -> None:
        """Count one more of ``counter``, and announce it if it reached a milestone."""
        outcome = self._companion.count(counter)
        if outcome is not None:
            self._announce(outcome)

    def announce_found(self) -> None:
        """Announce the secrets changes have found since last asked."""
        for outcome in self._companion.take_found():
            self._announce(outcome)

    def start(self) -> None:
        """Count each minute in front, from now on (once)."""
        if self._timer is None:
            self._next()

    def stop(self) -> None:
        """Stop counting minutes."""
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None

    def save(self) -> None:
        """Save what's counted, on another thread (the app going to the background)."""
        threading.Thread(target=self._save, name="numbergoup-counts", daemon=True).start()

    def _next(self) -> None:
        self._timer = threading.Timer(MINUTE_SECONDS, self._minute)
        self._timer.daemon = True
        self._timer.start()

    def _minute(self) -> None:
        if self.in_front:
            self.count(MINUTES)
        self._save()
        with contextlib.suppress(sqlite3.Error, OSError):  # (looked for again next minute)
            self._companion.discover()  # what the minutes, the taps and syncing found
        if self.in_front:
            self.announce_found()
        if self._timer is not None:
            self._next()

    def _save(self) -> None:
        with contextlib.suppress(sqlite3.Error, OSError):  # they wait for the next save
            self._companion.save_counts()
