"""The phone app syncing by itself, and coming and going from the front.

:class:`Syncing` is the part of the app that runs
:class:`~numbergoup.ui_mobile.autosync.AutoSync` while a profile is open: when
it opens, when the app comes back to the front, a few seconds after each
change, and as the app goes to the background with changes waiting. Every
sync shows in the top bar's sync button
(:class:`~numbergoup.ui_mobile.views.sync_mark.SyncMark`): it turns, then
ticks, with what came in and how it went in its tooltip; only a sync asked for
that failed says why in a message. A game pauses in the background, and its
clock stops.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flet as ft

from numbergoup.sync.session import SyncResult
from numbergoup.ui_mobile.autosync import AutoSync
from numbergoup.ui_mobile.views.app_parts.core import AppCore, problem_text
from numbergoup.ui_mobile.views.game_view import stop_game


def sync_text(result: SyncResult) -> str:
    """Return the message after a sync."""
    name = result.peer_name or "the computer"
    if not (result.sent or result.received):
        return f"Synced with {name}: nothing new."
    return f"Synced with {name}: {result.received} in, {result.sent} out."


class Syncing(AppCore):
    """The phone app's syncing, and its going to the background and back (a part of it)."""

    if TYPE_CHECKING:  # what it uses from the app's other parts

        def _redraw(self) -> None:
            """Redraw the tab that's showing (``screens``)."""

    def sync(self) -> None:
        """Sync the open profile with the computer now (Sync in the top bar)."""
        if self._auto is None:
            return
        self._auto.now(asked=True)

    def _start_syncing(self) -> None:
        """Sync now, then by itself while the profile is open."""
        if self._auto is None:
            self._auto = AutoSync(
                self._companion.sync,
                done=self._synced,
                failed=self._sync_failed,
                started=self._sync_started,
            )
            self._companion.changed = self._auto.soon
        self._auto.now()
        self._counter.start()

    def stop_syncing(self) -> None:
        """Stop syncing and counting minutes by itself (locked, or this page was replaced)."""
        self._counter.stop()
        if self._auto is not None:
            self._auto.stop()
            self._auto = None
        self._companion.changed = lambda: None

    def _sync_started(self, _asked: bool) -> None:
        if self._sync_mark is not None:
            self._sync_mark.started()

    def _synced(self, result: SyncResult, _asked: bool) -> None:
        if self._sync_mark is not None:
            self._sync_mark.done(sync_text(result), result.received)
        if result.received and self._screens and self._game is None:  # (a game plays on)
            self._redraw()

    def _sync_failed(self, error: Exception, asked: bool) -> None:
        if self._sync_mark is not None:
            self._sync_mark.failed(problem_text(error), asked)
        if asked:  # by itself, it stays quiet (the computer may just be off)
            self.toast(problem_text(error), error=True)

    def _lifecycle(self, event: ft.AppLifecycleStateChangeEvent) -> None:
        self._counter.in_front = event.state == ft.AppLifecycleState.RESUME
        if event.state in (ft.AppLifecycleState.PAUSE, ft.AppLifecycleState.HIDE):
            self._counter.save()
        if self._game is not None:  # in the background, a game pauses and its clock stops
            if event.state == ft.AppLifecycleState.RESUME:
                self._game.start()
            elif event.state in (ft.AppLifecycleState.PAUSE, ft.AppLifecycleState.HIDE):
                stop_game(self._game)
        if self._auto is None:
            return
        if event.state == ft.AppLifecycleState.RESUME:
            self._auto.now()
        elif event.state in (ft.AppLifecycleState.PAUSE, ft.AppLifecycleState.HIDE):
            self._auto.flush()
