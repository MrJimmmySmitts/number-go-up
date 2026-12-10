"""Making a profile on the phone: a name and password, then its recovery key."""

from __future__ import annotations

import flet as ft

from numbergoup.design import BODY_LARGE, TITLE_LARGE
from numbergoup.profiles import MAX_PROFILE_NAME_LENGTH, MIN_PASSWORD_LENGTH
from numbergoup.ui_mobile.views.host import ScreenHost


def create_screen(host: ScreenHost) -> ft.Control:
    """Return the screen that makes a profile (then shows its recovery key)."""
    body = ft.Column(spacing=16, scroll=ft.ScrollMode.AUTO)
    name = ft.TextField(
        label="Your name",
        max_length=MAX_PROFILE_NAME_LENGTH,
        capitalization=ft.TextCapitalization.WORDS,
        autofocus=True,
    )
    password = ft.TextField(
        label=f"Password ({MIN_PASSWORD_LENGTH}+ characters)",
        password=True,
        can_reveal_password=True,
    )
    again = ft.TextField(label="Password again", password=True, can_reveal_password=True)
    status = ft.Text("", color=host.colours.muted)
    button = ft.FilledButton("Create profile", icon=ft.Icons.PERSON_ADD)

    def create(_event: object = None) -> None:
        if password.value != again.value:
            status.value = "The passwords don't match."
            status.color = host.colours.red
            host.page.update()
            return
        button.disabled = True
        status.value = "Creating your profile…"
        status.color = host.colours.muted
        host.page.update()

        def failed() -> None:
            button.disabled = False
            status.value = ""
            host.page.update()

        host.in_background(
            lambda: host.companion.create(name.value, password.value),
            lambda code: show_recovery_key(host, body, str(code)),
            failed,
        )

    button.on_click = create
    again.on_submit = create
    body.controls = [
        ft.Text("Create a profile", size=24, weight=ft.FontWeight.W_700),
        ft.Text(
            "Everything in a profile is encrypted with its password, and stays on this"
            " phone unless you add it to a computer.",
            size=BODY_LARGE.size,
        ),
        name,
        password,
        again,
        button,
        status,
        ft.TextButton("Back", icon=ft.Icons.ARROW_BACK, on_click=lambda _e: host.show_login()),
    ]
    return ft.Container(content=body, padding=24, expand=True)


def show_recovery_key(host: ScreenHost, body: ft.Column, code: str) -> None:
    """Fill ``body`` with the new profile's recovery key; Continue opens the profile."""
    status = ft.Text("", color=host.colours.red)
    saved = ft.Checkbox(label="I've saved my recovery key somewhere safe")

    def done(_event: object = None) -> None:
        if not saved.value:
            status.value = "Tick the box once you've saved your recovery key."
            host.page.update()
            return
        host.show_main()

    body.controls = [
        ft.Text("Save your recovery key", size=24, weight=ft.FontWeight.W_700),
        ft.Text(
            "If you forget your password, this key is the only way back into your data. Write"
            " it down or keep it in a password manager. It won't be shown again.",
            size=BODY_LARGE.size,
        ),
        ft.Container(
            content=ft.Text(
                code, size=TITLE_LARGE.size, weight=ft.FontWeight.W_700, selectable=True
            ),
            padding=16,
            border_radius=12,
            bgcolor=host.colours.primary_soft,
        ),
        saved,
        ft.FilledButton("Continue", icon=ft.Icons.ARROW_FORWARD, on_click=done),
        status,
    ]
    host.page.update()
