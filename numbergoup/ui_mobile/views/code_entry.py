"""The screen for typing the one-time code a computer shows (linking and giving share it)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import flet as ft

from numbergoup.design import BODY_LARGE, TITLE_LARGE
from numbergoup.ui_mobile.views.host import ScreenHost


@dataclass(frozen=True)
class CodeEntry:
    """What a code screen says and does.

    ``run`` is given the code and the address typed, and runs in the background;
    ``done`` is given what it returns. ``back`` leaves the screen.
    """

    title: str
    steps: str
    action: str  # the button's word, also used in the "can't find it" hint
    icon: ft.IconData
    run: Callable[[str, str], Any]
    done: Callable[[Any], None]
    back: Callable[[], None]


def code_screen(host: ScreenHost, entry: CodeEntry) -> ft.Control:
    """Return a screen that sends the code typed to a computer, as ``entry`` says."""
    code = ft.TextField(
        label="Code from the computer",
        hint_text="ABCDE-FGHJK",
        capitalization=ft.TextCapitalization.CHARACTERS,
        autofocus=True,
        text_size=TITLE_LARGE.size,
    )
    address = ft.TextField(label="Computer's address (optional)", hint_text="192.168.1.20")
    status = ft.Text("", color=host.colours.muted)
    button = ft.FilledButton(entry.action, icon=entry.icon)

    def send(_event: object = None) -> None:
        button.disabled = True
        status.value = "Looking for the computer…"
        host.page.update()

        def failed() -> None:
            button.disabled = False
            status.value = ""
            host.page.update()

        host.in_background(lambda: entry.run(code.value, address.value), entry.done, failed)

    button.on_click = send
    code.on_submit = send
    return ft.Container(
        content=ft.Column(
            [
                ft.Text(entry.title, size=24, weight=ft.FontWeight.W_700),
                ft.Text(entry.steps, size=BODY_LARGE.size),
                code,
                button,
                status,
                ft.ExpansionTile(
                    title="Can't find the computer?",
                    controls=[
                        ft.Text(
                            "Type the address shown under the code on the computer, then"
                            f" {entry.action} again.",
                            color=host.colours.muted,
                        ),
                        address,
                    ],
                ),
                ft.TextButton(
                    "Back", icon=ft.Icons.ARROW_BACK, on_click=lambda _event: entry.back()
                ),
            ],
            spacing=16,
            scroll=ft.ScrollMode.AUTO,
        ),
        padding=24,
        expand=True,
    )
