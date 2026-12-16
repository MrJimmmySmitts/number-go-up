"""The phone app (Flet): login, making or linking a profile, then five tabs.

The five tabs (Square, Write, Plan, Coffers and Play) hold the Town Square, the Journal and
Notes, the Calendar and Quest Board, the Coffers, and Side Quests and Records.

:class:`PhoneApp` is the :class:`~numbergoup.ui_mobile.views.host.ScreenHost`
the screens use. Everything about profiles, pairing and syncing is in
:class:`~numbergoup.ui_mobile.companion.Companion`, which has no toolkit.

It syncs by itself (:class:`~numbergoup.ui_mobile.autosync.AutoSync`) when a
profile opens, when the app comes back to the front, a few seconds after each
change, and as the app goes to the background with changes waiting. Those
syncs show only in the top bar's sync button, which turns while one runs.

Each concern is its own part in :mod:`numbergoup.ui_mobile.views.app_parts`:
:class:`~numbergoup.ui_mobile.views.app_parts.core.AppCore` (what the screens
may use, which the others build on),
:class:`~numbergoup.ui_mobile.views.app_parts.screens.Screens`,
:class:`~numbergoup.ui_mobile.views.app_parts.syncing.Syncing` and
:class:`~numbergoup.ui_mobile.views.app_parts.sound.SoundButton`. This class
joins them, sets up the page, and locks the profile.
"""

from __future__ import annotations

import flet as ft

from numbergoup.design import BODY_MEDIUM, SPACE_S
from numbergoup.domain.about import about_lines, title_text
from numbergoup.domain.constants import APP_NAME
from numbergoup.domain.progress import Outcome
from numbergoup.motion import Motion
from numbergoup.palette import DEFAULT_THEME
from numbergoup.sound import SoundPlayer
from numbergoup.ui_mobile.companion import Companion
from numbergoup.ui_mobile.device_keys import FletDeviceKeys
from numbergoup.ui_mobile.paths import phone_data_dir
from numbergoup.ui_mobile.views.app_parts.counting import PhoneCounter
from numbergoup.ui_mobile.views.app_parts.screens import Screens
from numbergoup.ui_mobile.views.app_parts.sound import SoundButton
from numbergoup.ui_mobile.views.app_parts.syncing import Syncing
from numbergoup.ui_mobile.views.moments import announce
from numbergoup.ui_mobile.views.sound_output import FletOutput


class PhoneApp(Screens, Syncing, SoundButton):
    """The whole app on one page."""

    def __init__(self, page: ft.Page, companion: Companion) -> None:
        """Run on ``page`` with ``companion``'s profiles."""
        self._page = page
        self._companion = companion
        self._screens = []
        self._coin = None
        self._auto = None
        self._sync_mark = None
        self._game = None
        self._counting_item = None
        self._palette = DEFAULT_THEME
        self._motion = Motion.FULL
        # Full-volume files; FletOutput sets the volume. Made here, while Flet is
        # handling the page, so its audio is registered with it.
        self._sounds = SoundPlayer(companion.store.folder / "sounds", False)
        self._output = FletOutput(page, self._sounds.files())
        self._sounds.output = self._output
        # The Keystore, for Remember me; made here too, so Flet registers it with the page.
        companion.use_device_keys(FletDeviceKeys(page))
        # The screen showing; each new one fades in (as the Animations setting says).
        self._body = ft.Container(expand=True)
        page.title = APP_NAME
        page.dark_theme = ft.Theme(color_scheme_seed=DEFAULT_THEME.primary)
        page.theme_mode = ft.ThemeMode.DARK  # every theme is dark
        page.on_app_lifecycle_state_change = self._lifecycle
        self._counter = PhoneCounter(companion, self._announce)
        self._counter.watch(page)
        page.add(ft.SafeArea(self._body, expand=True))

    def _announce(self, outcome: Outcome) -> None:
        """Announce a milestone or a secret found; the tab behind it shows it at once."""
        announce(self, outcome, _said(outcome))
        if outcome.secrets and self._screens and self._game is None:  # (a game plays on)
            self._redraw()

    def about(self) -> None:
        """Show the version, the maker, the licence and the privacy promise."""
        dialog = ft.AlertDialog(
            title=ft.Text(title_text()),
            content=ft.Column(
                [ft.Text(line, size=BODY_MEDIUM.size, selectable=True) for line in about_lines()],
                tight=True,
                spacing=SPACE_S,
            ),
            actions=[ft.TextButton("Close", on_click=lambda _e: self._page.pop_dialog())],
        )
        self._page.show_dialog(dialog)

    def lock(self) -> None:
        """Close the profile and go back to the login screen, with it still chosen.

        It also turns Remember me off on this phone (in the background: the Keystore
        answers on the screen's loop).
        """
        profile = self._companion.profile
        remembered = profile is not None and self._companion.remember.is_remembered(profile.id)
        self.stop_syncing()
        self._sounds.stop()
        self._sounds.enabled = False
        self._companion.lock()
        self.in_background(self._companion.forget_remembered(), lambda _done: None)
        message = "Locked. Remember me is off on this phone." if remembered else ""
        self.show_login(message, profile.id if profile else "")


def _said(outcome: Outcome) -> str:
    """Return what a milestone or a secret found says (in a pop-up, never inline)."""
    return " ".join((*outcome.secrets, *(milestone.text for milestone in outcome.milestones)))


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
