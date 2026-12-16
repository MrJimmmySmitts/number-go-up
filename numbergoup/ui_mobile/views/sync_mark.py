"""The top bar's sync button, which shows a sync instead of saying it in a pop-up.

While a sync runs, its arrows turn (a turn at a time, each an implicit rotation, so one
small update a turn is sent). Once it's done the arrows finish their turn and become a
tick for a moment, with a badge of what came in, and the tooltip says how it went. A sync
the person asked for that failed shows a warning sign in red until the next one, and
still says why (a problem needs words). At Reduced and Off Animations nothing turns: the
arrows light up while it syncs, and the tick shows at once.
"""

from __future__ import annotations

import asyncio
import math
from collections.abc import Callable
from typing import TYPE_CHECKING

import flet as ft

from numbergoup.design import roles
from numbergoup.motion import Motion, moves

if TYPE_CHECKING:
    from sketchkit.palette import Palette

TURN_MS = 800
"""How long the arrows take to turn once."""
TICK_SECONDS = 2.0
"""How long the tick stays after a sync."""
SYNC_TIP = "Sync with the computer now"


class SyncMark:
    """The sync button and its states: still, turning, done or failed."""

    def __init__(
        self, page: ft.Page, colours: Palette, motion: Motion, tap: Callable[[], None]
    ) -> None:
        """Make the button, which runs ``tap`` when tapped."""
        self.page = page
        self.colours = colours
        self.motion = motion
        self.syncing = False
        self.turns = 0
        self._ending: str | None = None
        """What to show once the arrows finish turning: a badge (``""``: none)."""
        self.button = ft.IconButton(
            ft.Icons.SYNC,
            tooltip=SYNC_TIP,
            on_click=lambda _e: tap(),
            rotate=ft.Rotate(0),
            animate_rotation=ft.Animation(TURN_MS, ft.AnimationCurve.EASE_IN_OUT)
            if moves(motion)
            else None,
            on_animation_end=self._turned,
        )

    def started(self) -> None:
        """A sync began: turn the arrows (or light them, not moving)."""
        self.syncing = True
        self._ending = None
        self.button.icon = ft.Icons.SYNC
        self.button.badge = None
        if moves(self.motion):
            self.button.icon_color = None
            self._turn()
        else:
            self.button.icon_color = roles(self.colours).accent_text
            self._update()

    def done(self, said: str, received: int) -> None:
        """The sync worked (``said``: how it went): a tick, with what came in."""
        self.syncing = False
        self.button.tooltip = f"{said} Tap to sync again."
        self._ending = f"+{received}" if received else ""
        if not moves(self.motion) or self.turns == 0:
            self._tick()

    def failed(self, why: str, asked: bool) -> None:
        """The sync failed: a warning if it was asked for, else quietly back to still."""
        self.syncing = False
        self._ending = None
        if asked:
            self.button.icon = ft.Icons.SYNC_PROBLEM
            self.button.icon_color = roles(self.colours).danger
            self.button.tooltip = f"{why} Tap to try again."
        else:
            self.button.icon_color = None
        self._update()

    def _turn(self) -> None:
        self.turns += 1
        self.button.rotate = ft.Rotate(self.turns * 2 * math.pi)
        self._update()

    def _turned(self, _event: object = None) -> None:
        """One turn is over: another while it syncs, else the tick."""
        if self.syncing:
            self._turn()
        elif self._ending is not None:
            self._tick()

    def _tick(self) -> None:
        ending, self._ending = self._ending or "", None
        self.button.icon = ft.Icons.CHECK_CIRCLE_OUTLINE
        self.button.icon_color = roles(self.colours).success
        self.button.badge = ending or None
        self._update()
        self.page.run_task(self._settle)

    async def _settle(self) -> None:
        """Back to the arrows after a moment (unless another sync began)."""
        await asyncio.sleep(TICK_SECONDS)
        if not self.syncing and self.button.icon == ft.Icons.CHECK_CIRCLE_OUTLINE:
            self.button.icon = ft.Icons.SYNC
            self.button.icon_color = None
            self.button.badge = None
            self._update()

    def _update(self) -> None:
        try:
            self.button.update()
        except RuntimeError:  # (not on the page yet: it shows as it is once it is)
            return
