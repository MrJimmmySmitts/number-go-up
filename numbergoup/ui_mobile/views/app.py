"""The phone app (Flet): login, making or linking a profile, then Today, Tavern and Records.

:class:`PhoneApp` is the :class:`~numbergoup.ui_mobile.views.host.ScreenHost`
the screens use. Everything about profiles, pairing and syncing is in
:class:`~numbergoup.ui_mobile.companion.Companion`, which has no toolkit.

It syncs by itself (:class:`~numbergoup.ui_mobile.autosync.AutoSync`) when a
profile opens, when the app comes back to the front, a few seconds after each
change, and as the app goes to the background with changes waiting. Those
syncs stay quiet unless something comes in; Sync in the top bar says how it went.
"""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Callable
from typing import Any

import flet as ft
from sketchkit.palette import Palette

from numbergoup.domain.about import about_lines, title_text
from numbergoup.domain.constants import APP_NAME
from numbergoup.domain.errors import UserError
from numbergoup.games.cabinets import Cabinet
from numbergoup.palette import DARK, LIGHT
from numbergoup.sound import SoundPlayer, volume_gain
from numbergoup.sync.session import SyncResult
from numbergoup.ui_mobile.arcade.shelf import on_phone, phone_spec_for
from numbergoup.ui_mobile.autosync import AutoSync
from numbergoup.ui_mobile.companion import Companion
from numbergoup.ui_mobile.paths import phone_data_dir
from numbergoup.ui_mobile.views.create_view import create_screen
from numbergoup.ui_mobile.views.game_view import GameScreen
from numbergoup.ui_mobile.views.give_view import give_screen
from numbergoup.ui_mobile.views.link_view import link_screen
from numbergoup.ui_mobile.views.login_view import login_screen
from numbergoup.ui_mobile.views.records_view import RecordsScreen
from numbergoup.ui_mobile.views.shed_view import ShedScreen
from numbergoup.ui_mobile.views.sound_output import FletOutput
from numbergoup.ui_mobile.views.tavern_view import TavernScreen
from numbergoup.ui_mobile.views.today_view import TodayScreen

PROBLEMS = (UserError, OSError, sqlite3.Error)
TAVERN = 1  # the Tavern's tab


def problem_text(error: Exception) -> str:
    """Return the message for something that went wrong."""
    return str(error) if isinstance(error, PROBLEMS) else f"Something went wrong: {error}"


def sync_text(result: SyncResult) -> str:
    """Return the message after a sync."""
    name = result.peer_name or "the computer"
    if not (result.sent or result.received):
        return f"Synced with {name}: nothing new."
    return f"Synced with {name}: {result.received} in, {result.sent} out."


class PhoneApp:
    """The whole app on one page."""

    def __init__(self, page: ft.Page, companion: Companion) -> None:
        """Run on ``page`` with ``companion``'s profiles."""
        self._page = page
        self._companion = companion
        self._screens: list[TodayScreen | TavernScreen | RecordsScreen] = []  # by tab
        self._auto: AutoSync | None = None
        self._game: GameScreen | ShedScreen | None = None  # the game on screen, if one is
        # Full-volume files; FletOutput sets the volume. Made here, while Flet is
        # handling the page, so its audio is registered with it.
        self._sounds = SoundPlayer(companion.store.folder / "sounds", False)
        self._output = FletOutput(page, self._sounds.files())
        self._sounds.output = self._output
        self._body = ft.Container(expand=True)
        page.title = APP_NAME
        page.theme = ft.Theme(color_scheme_seed=LIGHT.primary)
        page.dark_theme = ft.Theme(color_scheme_seed=DARK.primary)
        page.theme_mode = ft.ThemeMode.SYSTEM
        page.on_app_lifecycle_state_change = self._lifecycle
        page.add(ft.SafeArea(self._body, expand=True))

    # ----- what screens use -----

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
        """The palette for the phone's light or dark mode."""
        return DARK if self._page.platform_brightness == ft.Brightness.DARK else LIGHT

    def toast(self, message: str, *, error: bool = False) -> None:
        """Show ``message`` for a few seconds (in red if it's an ``error``)."""
        colours = self.colours
        # Inverse colours (dark on light in dark mode), or white on red for a problem.
        self._page.show_dialog(
            ft.SnackBar(
                ft.Text(message, color=colours.on_primary if error else colours.surface),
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

    # ----- screens -----

    def start(self) -> None:
        """Show the first screen: the open profile, else the login (or welcome) screen."""
        if self._companion.profile is not None:
            self.show_main()
        else:
            self.show_login()

    def _show(self, control: ft.Control) -> None:
        if self._game is not None:  # (leaving a game stops its clock)
            self._game.stop()
            self._game = None
        self._body.content = control
        self._page.update()

    def show_login(self, message: str = "", profile_id: str = "") -> None:
        """Show the login screen with ``message``, ``profile_id`` chosen."""
        self._page.appbar = None
        self._page.navigation_bar = None
        self._screens = []
        self._show(login_screen(self, message, profile_id))

    def show_link(self) -> None:
        """Show the screen that links the phone to a computer."""
        self._page.appbar = None
        self._page.navigation_bar = None
        self._show(link_screen(self))

    def show_create(self) -> None:
        """Show the screen that makes a profile on this phone."""
        self._page.appbar = None
        self._page.navigation_bar = None
        self._show(create_screen(self))

    def show_give(self) -> None:
        """Show the screen that adds the open profile to a computer."""
        self._page.appbar = None
        self._page.navigation_bar = None
        self._show(give_screen(self))

    def show_main(self, tab: int = 0) -> None:
        """Show the main screens for the open profile, on tab ``tab``."""
        profile = self._companion.profile
        self._start_sounds()
        self._start_syncing()
        self._screens = [TodayScreen(self), TavernScreen(self), RecordsScreen(self)]
        self._page.appbar = ft.AppBar(
            title=ft.Text(profile.name if profile else APP_NAME),
            actions=[
                self._sound_button(),
                ft.IconButton(ft.Icons.SYNC, tooltip="Sync", on_click=lambda _e: self.sync()),
                ft.IconButton(ft.Icons.LOCK, tooltip="Lock", on_click=lambda _e: self.lock()),
                ft.PopupMenuButton(
                    items=[
                        ft.PopupMenuItem(
                            "Add to a computer",
                            icon=ft.Icons.COMPUTER,
                            on_click=lambda _e: self.show_give(),
                        ),
                        ft.PopupMenuItem(
                            "About", icon=ft.Icons.INFO_OUTLINE, on_click=lambda _e: self.about()
                        ),
                    ],
                    tooltip="More",
                ),
            ],
        )
        self._page.navigation_bar = ft.NavigationBar(
            destinations=[
                ft.NavigationBarDestination(icon=ft.Icons.TODAY, label="Today"),
                ft.NavigationBarDestination(icon=ft.Icons.SPORTS_BAR, label="Tavern"),
                ft.NavigationBarDestination(icon=ft.Icons.EMOJI_EVENTS, label="Records"),
            ],
            selected_index=tab,
            on_change=lambda event: self._tab(int(event.control.selected_index)),
        )
        self._tab(tab)

    def show_game(self, cabinet: Cabinet) -> None:
        """Open ``cabinet``'s game full screen; the back arrow returns to the Tavern tab."""
        if not on_phone(cabinet):
            return
        self._page.navigation_bar = None
        self._page.appbar = ft.AppBar(
            leading=ft.IconButton(
                ft.Icons.ARROW_BACK,
                tooltip="The Tavern",
                on_click=lambda _e: self.show_main(TAVERN),
            ),
            title=ft.Text("The Tavern"),
        )
        spec = phone_spec_for(cabinet)
        screen = GameScreen(self, spec) if spec is not None else ShedScreen(self)
        self._show(ft.Container(screen.control, padding=12, expand=True))
        self._game = screen
        screen.start()

    def _tab(self, index: int) -> None:
        if not 0 <= index < len(self._screens):
            return
        screen = self._screens[index]
        self._show(screen.control)
        screen.refresh()

    # ----- actions -----

    def sync(self) -> None:
        """Sync the open profile with the computer now (Sync in the top bar)."""
        if self._auto is None:
            return
        self.toast("Syncing…")
        self._auto.now(asked=True)

    def _start_sounds(self) -> None:
        """Use the open profile's sound settings."""
        try:
            enabled, volume = self._companion.sound_settings()
        except PROBLEMS:
            enabled, volume = False, 0
        self._sounds.enabled = enabled and volume > 0
        self._output.set_gain(volume_gain(volume))

    def _sound_button(self) -> ft.IconButton:
        on = self._sounds.enabled
        return ft.IconButton(
            ft.Icons.VOLUME_UP if on else ft.Icons.VOLUME_OFF,
            tooltip="Sound on" if on else "Sound off",
            on_click=lambda event: self._toggle_sound(event.control),
        )

    def _toggle_sound(self, button: ft.IconButton) -> None:
        on = not self._sounds.enabled
        if not self.attempt(lambda: self._companion.set_sound(on)):
            return
        self._start_sounds()
        button.icon = ft.Icons.VOLUME_UP if on else ft.Icons.VOLUME_OFF
        button.tooltip = "Sound on" if on else "Sound off"
        self._page.update()
        if on:
            self._sounds.play("complete")

    def _start_syncing(self) -> None:
        """Sync now, then by itself while the profile is open."""
        if self._auto is None:
            self._auto = AutoSync(
                self._companion.sync, done=self._synced, failed=self._sync_failed
            )
            self._companion.changed = self._auto.soon
        self._auto.now()

    def stop_syncing(self) -> None:
        """Stop syncing by itself (locked, or this page was replaced)."""
        if self._auto is not None:
            self._auto.stop()
            self._auto = None
        self._companion.changed = lambda: None

    def _synced(self, result: SyncResult, asked: bool) -> None:
        if asked or result.received:
            self.toast(sync_text(result))
        if result.received and self._screens and self._game is None:  # (a game plays on)
            self._redraw()

    def _sync_failed(self, error: Exception, asked: bool) -> None:
        if asked:  # by itself, it stays quiet (the computer may just be off)
            self.toast(problem_text(error), error=True)

    def _lifecycle(self, event: ft.AppLifecycleStateChangeEvent) -> None:
        if self._game is not None:  # in the background, a game pauses and its clock stops
            if event.state == ft.AppLifecycleState.RESUME:
                self._game.start()
            elif event.state in (ft.AppLifecycleState.PAUSE, ft.AppLifecycleState.HIDE):
                self._game.stop()
        if self._auto is None:
            return
        if event.state == ft.AppLifecycleState.RESUME:
            self._auto.now()
        elif event.state in (ft.AppLifecycleState.PAUSE, ft.AppLifecycleState.HIDE):
            self._auto.flush()

    def _redraw(self) -> None:
        index = self._page.navigation_bar.selected_index if self._page.navigation_bar else 0
        self._tab(int(index))

    def about(self) -> None:
        """Show the version, the maker, the licence and the privacy promise."""
        dialog = ft.AlertDialog(
            title=ft.Text(title_text()),
            content=ft.Column(
                [ft.Text(line, size=13, selectable=True) for line in about_lines()],
                tight=True,
                spacing=10,
            ),
            actions=[ft.TextButton("Close", on_click=lambda _e: self._page.pop_dialog())],
        )
        self._page.show_dialog(dialog)

    def lock(self) -> None:
        """Close the profile and go back to the login screen, with it still chosen."""
        profile = self._companion.profile
        self.stop_syncing()
        self._sounds.stop()
        self._sounds.enabled = False
        self._companion.lock()
        self.show_login(profile_id=profile.id if profile else "")


_shared: list[Companion] = []  # one per process: see main()
_apps: list[PhoneApp] = []  # the app on the newest page


async def main(page: ft.Page) -> None:
    """Start the app on ``page``.

    Android can close the screen but keep the process (and so the open
    profile) alive, then start a new page when the app is reopened. The
    companion is kept for the whole process, so the new page picks up where
    the old one was instead of finding the profile locked by itself.
    """
    if not _shared:
        name = "Phone"
        try:
            info = await page.get_device_info()
            name = str(getattr(info, "model", "") or getattr(info, "computer_name", "") or name)
        except Exception:  # noqa: BLE001 - the name is only for show on the computer
            name = "Phone"
        _shared.append(Companion(phone_data_dir(), name=name[:40]))
    for old in _apps:
        old.stop_syncing()
    _apps[:] = [PhoneApp(page, _shared[0])]
    _apps[0].start()
