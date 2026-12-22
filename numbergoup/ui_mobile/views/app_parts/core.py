"""What every screen may use from the phone app: the page, the companion, colours and messages.

:class:`AppCore` holds what the app's parts share and gives the screens the
basics of their host: the page, the companion, the sounds, the palette for
the phone's light or dark mode, a message at the bottom of the screen, and
running work now or in the background with any problem shown.
"""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

import flet as ft
from sketchkit.palette import Palette

from numbergoup.design import BODY_MEDIUM
from numbergoup.domain.errors import UserError
from numbergoup.motion import Motion
from numbergoup.palette import DEFAULT_THEME
from numbergoup.sound import SoundPlayer
from numbergoup.ui_mobile.companion import Companion
from numbergoup.ui_mobile.views.pictures import coin_line

if TYPE_CHECKING:
    from arcadeshell.flet.screen import GameScreen
    from arcadeshell.flet.tour import PhoneTour
    from greenhouse.phone.screen import GreenhouseScreen

    from numbergoup.ui_mobile.autosync import AutoSync
    from numbergoup.ui_mobile.views.app_parts.counting import PhoneCounter
    from numbergoup.ui_mobile.views.sound_output import FletOutput
    from numbergoup.ui_mobile.views.sync_mark import SyncMark
    from numbergoup.ui_mobile.views.tab_group import TabGroup

PROBLEMS = (UserError, OSError, sqlite3.Error)


def problem_text(error: Exception) -> str:
    """Return the message for something that went wrong."""
    return str(error) if isinstance(error, PROBLEMS) else f"Something went wrong: {error}"


class AppCore:
    """The phone app's shared state and its screens' basics: what its other parts build on."""

    _page: ft.Page
    _companion: Companion
    _sounds: SoundPlayer
    _output: FletOutput
    _body: ft.Container  # holds the screen showing, in a holder that fades in
    _screens: list[TabGroup]  # by tab of the bottom bar
    _coin: ft.Text | None  # the coin in the top bar, while a profile's tabs show
    _auto: AutoSync | None
    _sync_mark: SyncMark | None  # the top bar's sync button, while a profile's tabs show
    _counter: PhoneCounter  # taps, screens and minutes, counted
    _counting_item: ft.PopupMenuItem | None  # More's counting switch, once the bars are up
    _game: GameScreen | GreenhouseScreen | None  # the game on screen, if one is
    _locks_tour: PhoneTour | None = None  # the last tour taken of Magical Locks' modes
    _palette: Palette  # this phone's theme, read when a profile's screens are shown
    _motion: Motion  # how much this phone animates

    @property
    def page(self) -> ft.Page:
        """The Flet page everything is shown on."""
        return self._page

    @property
    def companion(self) -> Companion:
        """The phone's profiles, open book and syncing."""
        return self._companion

    @property
    def sounds(self) -> SoundPlayer:
        """Plays the sound effects."""
        return self._sounds

    @property
    def colours(self) -> Palette:
        """The palette: this phone's theme for the open profile (Midnight and Gold before)."""
        return self._palette

    @property
    def motion(self) -> Motion:
        """How much this phone animates (Full before a profile is open)."""
        return self._motion

    def _use_look(self) -> None:
        """Read this phone's theme and Animations, and colour the page with the theme."""
        try:
            self._palette = self._companion.colours()
            self._motion = self._companion.motion()
        except PROBLEMS:
            self._palette, self._motion = DEFAULT_THEME, Motion.FULL
        self._page.dark_theme = ft.Theme(color_scheme_seed=self._palette.primary)
        self._page.bgcolor = self._palette.bg

    def toast(self, message: str, *, error: bool = False) -> None:
        """Show ``message`` for a few seconds (in red if it's an ``error``)."""
        colours = self.colours
        # Inverse colours (dark on light in dark mode), or white on red for a problem.
        self._page.show_dialog(
            ft.SnackBar(
                coin_line(
                    message,
                    BODY_MEDIUM.size,
                    color=colours.on_primary if error else colours.surface,
                ),
                bgcolor=colours.red if error else colours.text,
                duration=ft.Duration(seconds=4),
                behavior=ft.SnackBarBehavior.FLOATING,  # above the bottom bar
            )
        )

    def attempt(self, work: Callable[[], Any]) -> bool:
        """Run ``work``; show a problem as a toast. Return whether it worked."""
        try:
            work()
        except PROBLEMS as error:
            self._sounds.play("refused")
            self.toast(str(error), error=True)
            return False
        return True

    def in_background(
        self,
        work: Callable[[], Any],
        done: Callable[[Any], None],
        failed: Callable[[], None] = lambda: None,
    ) -> None:
        """Run ``work`` on its own thread, then ``done`` with its result.

        A problem is shown as a toast and ``failed`` is called instead.
        """

        def run() -> None:
            try:
                result = work()
            except Exception as error:  # noqa: BLE001 - never leave a screen waiting
                self.toast(problem_text(error), error=True)
                failed()
                return
            done(result)

        # Our own thread, not page.run_thread: when Android reopens the app in the
        # same process, the first page's worker pool may have shut down with it.
        threading.Thread(target=run, name="numbergoup-work", daemon=True).start()
