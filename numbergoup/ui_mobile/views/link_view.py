"""Linking this phone to a computer: type the code the computer shows."""

from __future__ import annotations

import flet as ft

from numbergoup.profiles import Profile
from numbergoup.ui_mobile.views.host import ScreenHost


def link_screen(host: ScreenHost) -> ft.Control:
    """Return the pairing screen."""
    code = ft.TextField(
        label="Code from the computer",
        hint_text="ABCDE-FGHJK",
        capitalization=ft.TextCapitalization.CHARACTERS,
        autofocus=True,
        text_size=20,
    )
    address = ft.TextField(label="Computer's address (optional)", hint_text="192.168.1.20")
    status = ft.Text("", color=host.colours.muted)
    button = ft.FilledButton("Link", icon=ft.Icons.LINK)

    def pair(_event: object = None) -> None:
        button.disabled = True
        status.value = "Looking for the computer…"
        host.page.update()

        def done(profile: Profile) -> None:
            host.show_login(
                f"{profile.name} is on this phone now. Unlock it with the same password as on"
                " the computer.",
                profile.id,
            )

        def failed() -> None:
            button.disabled = False
            status.value = ""
            host.page.update()

        host.in_background(lambda: host.companion.pair(code.value, address.value), done, failed)

    button.on_click = pair
    code.on_submit = pair
    return ft.Container(
        content=ft.Column(
            [
                ft.Text("Link to a computer", size=24, weight=ft.FontWeight.W_700),
                ft.Text(
                    "1. On the computer, open Number Go Up and choose Link a phone.\n"
                    "2. Make sure this phone is on the same Wi-Fi.\n"
                    "3. Type the code it shows. Each code works once, for 5 minutes.",
                    size=15,
                ),
                code,
                button,
                status,
                ft.ExpansionTile(
                    title="Can't find the computer?",
                    controls=[
                        ft.Text(
                            "Type the address shown under the code on the computer, then"
                            " Link again.",
                            color=host.colours.muted,
                        ),
                        address,
                    ],
                ),
                ft.TextButton(
                    "Back", icon=ft.Icons.ARROW_BACK, on_click=lambda _event: host.show_login()
                ),
            ],
            spacing=16,
            scroll=ft.ScrollMode.AUTO,
        ),
        padding=24,
        expand=True,
    )
