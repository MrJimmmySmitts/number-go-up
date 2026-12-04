"""Adding the open profile to a computer: type the code the computer shows."""

from __future__ import annotations

import flet as ft

from numbergoup.ui_mobile.views.host import ScreenHost


def give_screen(host: ScreenHost) -> ft.Control:
    """Return the screen that gives a computer a copy of the open profile."""
    code = ft.TextField(
        label="Code from the computer",
        hint_text="ABCDE-FGHJK",
        capitalization=ft.TextCapitalization.CHARACTERS,
        autofocus=True,
        text_size=20,
    )
    address = ft.TextField(label="Computer's address (optional)", hint_text="192.168.1.20")
    status = ft.Text("", color=host.colours.muted)
    button = ft.FilledButton("Add", icon=ft.Icons.COMPUTER)

    def give(_event: object = None) -> None:
        button.disabled = True
        status.value = "Looking for the computer…"
        host.page.update()

        def done(computer: object) -> None:
            host.show_main()
            host.toast(
                f"Added to {computer}. Unlock it there with the same password; while it's"
                " open there, this phone syncs with it."
            )

        def failed() -> None:
            button.disabled = False
            status.value = ""
            host.page.update()

        host.in_background(lambda: host.companion.give(code.value, address.value), done, failed)

    button.on_click = give
    code.on_submit = give
    return ft.Container(
        content=ft.Column(
            [
                ft.Text("Add to a computer", size=24, weight=ft.FontWeight.W_700),
                ft.Text(
                    "1. Install Number Go Up on the computer (it's free) and open it.\n"
                    "2. On its list of profiles, choose Add a profile from a phone.\n"
                    "3. Make sure this phone is on the same Wi-Fi, and type the code it shows."
                    " Each code works once, for 5 minutes.",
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
                            " Add again.",
                            color=host.colours.muted,
                        ),
                        address,
                    ],
                ),
                ft.TextButton(
                    "Back", icon=ft.Icons.ARROW_BACK, on_click=lambda _event: host.show_main()
                ),
            ],
            spacing=16,
            scroll=ft.ScrollMode.AUTO,
        ),
        padding=24,
        expand=True,
    )
