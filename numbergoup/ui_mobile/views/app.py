"""The phone app (Flet): the login and link screens, then Today and Records with Sync.

:class:`PhoneApp` is the :class:`~numbergoup.ui_mobile.views.host.ScreenHost`
the screens use. Everything about profiles, pairing and syncing is in
:class:`~numbergoup.ui_mobile.companion.Companion`, which has no toolkit.
"""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Callable
from typing import Any

import flet as ft

from numbergoup.domain.constants import APP_NAME
from numbergoup.domain.errors import UserError
from numbergoup.palette import DARK, LIGHT, Palette
from numbergoup.sync.session import SyncResult
from numbergoup.ui_mobile.companion import Companion
from numbergoup.ui_mobile.paths import phone_data_dir
from numbergoup.ui_mobile.views.link_view import link_screen
from numbergoup.ui_mobile.views.login_view import login_screen
from numbergoup.ui_mobile.views.records_view import RecordsScreen
from numbergoup.ui_mobile.views.today_view import TodayScreen

PROBLEMS = (UserError, OSError, sqlite3.Error)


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
        self._today: TodayScreen | None = None
        self._records: RecordsScreen | None = None
        self._body = ft.Container(expand=True)
        page.title = APP_NAME
        page.theme = ft.Theme(color_scheme_seed=LIGHT.primary)
        page.dark_theme = ft.Theme(color_scheme_seed=DARK.primary)
        page.theme_mode = ft.ThemeMode.SYSTEM
        page.add(ft.SafeArea(self._body, expand=True))

    # ----- what screens use -----

    @property
    def page(self) -> ft.Page:
        return self._page

    @property
    def companion(self) -> Companion:
        return self._companion

    @property
    def colours(self) -> Palette:
        return DARK if self._page.platform_brightness == ft.Brightness.DARK else LIGHT

    def toast(self, message: str, *, error: bool = False) -> None:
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
        def run() -> None:
            try:
                result = work()
            except PROBLEMS as error:
                self.toast(str(error), error=True)
                failed()
                return
            except Exception as error:  # noqa: BLE001 - never leave a screen waiting
                self.toast(f"Something went wrong: {error}", error=True)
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
        self._body.content = control
        self._page.update()

    def show_login(self, message: str = "", profile_id: str = "") -> None:
        self._page.appbar = None
        self._page.navigation_bar = None
        self._today = self._records = None
        self._show(login_screen(self, message, profile_id))

    def show_link(self) -> None:
        self._page.appbar = None
        self._page.navigation_bar = None
        self._show(link_screen(self))

    def show_main(self) -> None:
        profile = self._companion.profile
        self._today = TodayScreen(self)
        self._records = RecordsScreen(self)
        self._page.appbar = ft.AppBar(
            title=ft.Text(profile.name if profile else APP_NAME),
            actions=[
                ft.IconButton(ft.Icons.SYNC, tooltip="Sync", on_click=lambda _e: self.sync()),
                ft.IconButton(ft.Icons.LOCK, tooltip="Lock", on_click=lambda _e: self.lock()),
            ],
        )
        self._page.navigation_bar = ft.NavigationBar(
            destinations=[
                ft.NavigationBarDestination(icon=ft.Icons.TODAY, label="Today"),
                ft.NavigationBarDestination(icon=ft.Icons.EMOJI_EVENTS, label="Records"),
            ],
            on_change=lambda event: self._tab(int(event.control.selected_index)),
        )
        self._tab(0)

    def _tab(self, index: int) -> None:
        screen = self._today if index == 0 else self._records
        if screen is None:
            return
        self._show(screen.control)
        screen.refresh()

    # ----- actions -----

    def sync(self) -> None:
        """Sync the open profile with the computer, then redraw."""
        self.toast("Syncing…")

        def done(result: SyncResult) -> None:
            self.toast(sync_text(result))
            self._redraw()

        self.in_background(self._companion.sync, done)

    def _redraw(self) -> None:
        index = self._page.navigation_bar.selected_index if self._page.navigation_bar else 0
        self._tab(int(index))

    def lock(self) -> None:
        """Close the profile and go back to the login screen, with it still chosen."""
        profile = self._companion.profile
        self._companion.lock()
        self.show_login(profile_id=profile.id if profile else "")


_shared: list[Companion] = []  # one per process: see main()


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
    PhoneApp(page, _shared[0]).start()
