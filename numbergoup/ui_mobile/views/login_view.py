"""The first screen: pick a profile and unlock it, or link this phone to a computer."""

from __future__ import annotations

import flet as ft

from numbergoup.domain.constants import APP_NAME
from numbergoup.profiles import Profile
from numbergoup.ui_mobile.views.host import ScreenHost


def login_screen(host: ScreenHost, message: str = "", profile_id: str = "") -> ft.Control:
    """Return the login screen (the welcome screen when there are no profiles yet).

    ``profile_id`` is chosen first (the one just linked or locked), else the first.
    """
    profiles = host.companion.profiles()
    title = ft.Text(APP_NAME, size=30, weight=ft.FontWeight.W_700)
    link = ft.TextButton(
        "Link another profile" if profiles else "Link to a computer",
        icon=ft.Icons.LINK,
        on_click=lambda _event: host.show_link(),
    )
    if not profiles:
        return _column(
            [
                title,
                ft.Text(
                    "This app works alongside Number Go Up on your computer. Link it once,"
                    " then your tasks, journal and XP sync over Wi-Fi.",
                    size=15,
                ),
                ft.FilledButton(
                    "Link to a computer",
                    icon=ft.Icons.LINK,
                    on_click=lambda _event: host.show_link(),
                ),
                ft.Text(message, color=host.colours.muted),
            ]
        )

    first = next((p for p in profiles if p.id == profile_id), profiles[0])
    chosen: dict[str, Profile] = {"profile": first}
    picker = ft.Dropdown(
        label="Profile",
        value=first.id,
        options=[ft.DropdownOption(key=p.id, text=p.name) for p in profiles],
        visible=len(profiles) > 1,
        on_select=lambda event: chosen.update(
            profile=next(p for p in profiles if p.id == event.control.value)
        ),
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
            lambda: host.companion.unlock(profile.id, password.value),
            lambda _result: host.show_main(),
            failed,
        )

    button.on_click = unlock
    password.on_submit = unlock
    heading = profiles[0].name if len(profiles) == 1 else "Unlock a profile"
    return _column([title, ft.Text(heading, size=18), picker, password, button, status, link])


def _column(controls: list[ft.Control]) -> ft.Control:
    return ft.Container(
        content=ft.Column(controls, spacing=16, scroll=ft.ScrollMode.AUTO),
        padding=24,
        expand=True,
    )
