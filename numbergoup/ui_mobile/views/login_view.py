"""The first screen: pick a profile and unlock it, make one, or link to a computer.

Remember me, ticked as it unlocks, opens the profile without its password next
time (see :mod:`numbergoup.remember`); it's shown only where the phone can keep a key.
"""

from __future__ import annotations

import flet as ft

from numbergoup.design import BODY_LARGE, DISPLAY, TITLE_MEDIUM
from numbergoup.domain.constants import APP_NAME
from numbergoup.profiles import Profile
from numbergoup.ui_mobile.views.host import ScreenHost

REMEMBER_TIP = (
    "Opens this profile without its password next time, on this phone only. Its key is kept"
    " in the phone's Keystore, never your password. Lock turns it off."
)


def login_screen(host: ScreenHost, message: str = "", profile_id: str = "") -> ft.Control:
    """Return the login screen (the welcome screen when there are no profiles yet).

    ``profile_id`` is chosen first (the one just linked or locked), else the first.
    """
    profiles = host.companion.profiles()
    title = ft.Text(APP_NAME, size=DISPLAY.size, weight=ft.FontWeight.W_700)
    if not profiles:
        return _column(
            [
                title,
                ft.Text(
                    "Level up by doing real-life tasks, and keep a journal. Make a profile"
                    " here, or link to Number Go Up on your computer and sync over Wi-Fi.",
                    size=BODY_LARGE.size,
                ),
                ft.FilledButton(
                    "Create a profile",
                    icon=ft.Icons.PERSON_ADD,
                    on_click=lambda _event: host.show_create(),
                ),
                ft.OutlinedButton(
                    "Link to a computer",
                    icon=ft.Icons.LINK,
                    on_click=lambda _event: host.show_link(),
                ),
                ft.Text(message, color=host.colours.muted),
            ]
        )
    more = ft.Row(
        [
            ft.TextButton(
                "New profile", icon=ft.Icons.PERSON_ADD, on_click=lambda _e: host.show_create()
            ),
            ft.TextButton(
                "Link a profile", icon=ft.Icons.LINK, on_click=lambda _e: host.show_link()
            ),
        ],
        wrap=True,
    )

    first = next((p for p in profiles if p.id == profile_id), profiles[0])
    chosen: dict[str, Profile] = {"profile": first}
    remember = host.companion.remember
    keep = ft.Checkbox(
        label="Remember me on this phone",
        value=remember.is_remembered(first.id),
        visible=remember.available,
        tooltip=REMEMBER_TIP,
    )

    def pick(event: ft.Event[ft.Dropdown]) -> None:
        profile = next(p for p in profiles if p.id == event.control.value)
        chosen.update(profile=profile)
        keep.value = remember.is_remembered(profile.id)
        host.page.update()

    picker = ft.Dropdown(
        label="Profile",
        value=first.id,
        options=[ft.DropdownOption(key=p.id, text=p.name) for p in profiles],
        visible=len(profiles) > 1,
        on_select=pick,
    )
    password = ft.TextField(
        label="Password", password=True, can_reveal_password=True, autofocus=True
    )
    status = ft.Text(message, color=host.colours.muted)
    button = ft.FilledButton("Unlock", icon=ft.Icons.LOCK_OPEN)

    def unlock(_event: object = None) -> None:
        profile = chosen["profile"]
        button.disabled = True
        status.value = "Unlocking…"
        status.color = host.colours.muted
        host.page.update()

        def failed() -> None:
            button.disabled = False
            status.value = ""
            host.page.update()

        host.in_background(
            lambda: host.companion.unlock(profile.id, password.value, remember=bool(keep.value)),
            lambda _result: host.show_main(),
            failed,
        )

    button.on_click = unlock
    password.on_submit = unlock
    heading = profiles[0].name if len(profiles) == 1 else "Unlock a profile"
    return _column(
        [
            title,
            ft.Text(heading, size=TITLE_MEDIUM.size),
            picker,
            password,
            keep,
            button,
            status,
            more,
        ]
    )


def _column(controls: list[ft.Control]) -> ft.Control:
    return ft.Container(
        content=ft.Column(controls, spacing=16, scroll=ft.ScrollMode.AUTO),
        padding=24,
        expand=True,
    )
