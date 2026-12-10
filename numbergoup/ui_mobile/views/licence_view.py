"""The full version on the phone: its screen (paste a key), and a locked tab's banner.

A locked tab still shows what it holds, under a banner, with its controls
switched off (:func:`view_only`): it can be looked at and scrolled, not changed.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flet as ft

from numbergoup.design import BODY_LARGE, BODY_MEDIUM, CORNER_M
from numbergoup.domain.errors import UserError
from numbergoup.wording.licence import (
    KEY_HINT,
    TITLE,
    adds_lines,
    locked_text,
    owned_text,
    store_link,
)

if TYPE_CHECKING:
    from numbergoup.licensing import Feature
    from numbergoup.ui_mobile.views.host import ScreenHost


def view_only(host: ScreenHost, feature: Feature, control: ft.Control) -> ft.Control:
    """Return ``control`` (a locked tab) switched off, under a banner that offers the key."""
    banner = ft.Container(
        content=ft.Row(
            [
                ft.Icon(ft.Icons.LOCK_OUTLINE, size=18),
                ft.Text(locked_text(feature), size=BODY_MEDIUM.size, expand=True),
                ft.TextButton("Unlock", on_click=lambda _event: host.show_licence()),
            ],
            spacing=8,
        ),
        bgcolor=host.colours.primary_soft,
        border_radius=CORNER_M,
        padding=ft.Padding.symmetric(horizontal=12, vertical=4),
        margin=ft.Margin.only(left=8, right=8, top=8),
    )
    return ft.Column([banner, ft.Container(control, disabled=True, expand=True)], expand=True)


def licence_screen(host: ScreenHost) -> ft.Control:
    """Return the Full version screen: what it adds, and a key to paste (or the one kept)."""
    companion = host.companion
    summary = ft.Text("", size=BODY_LARGE.size)
    key = ft.TextField(label="Licence key", hint_text=KEY_HINT, multiline=True, min_lines=2)
    message = ft.Text("", color=host.colours.muted)
    unlock = ft.FilledButton("Unlock", icon=ft.Icons.LOCK_OPEN)
    remove = ft.TextButton("Remove the key", icon=ft.Icons.DELETE_OUTLINE)

    def fill() -> None:
        licence = companion.licence()
        summary.value = owned_text(licence) if licence else "\n".join(adds_lines())
        key.visible = unlock.visible = licence is None
        remove.visible = licence is not None

    def say(text: str, *, error: bool = False) -> None:
        message.value = text
        message.color = host.colours.red if error else host.colours.muted
        fill()
        host.page.update()

    def enter(_event: object = None) -> None:
        try:
            companion.enter_licence(key.value or "")
        except UserError as error:
            say(str(error), error=True)
            return
        key.value = ""
        say("Unlocked. Thank you for buying Number Go Up!")

    def forget(_event: object = None) -> None:
        companion.remove_licence()
        say("The key is removed. Everything you made is still here.")

    unlock.on_click = enter
    remove.on_click = forget
    controls: list[ft.Control] = [ft.Text(TITLE, size=24, weight=ft.FontWeight.W_700), summary]
    link = store_link()
    if link:
        controls.append(ft.TextButton("Get a key", icon=ft.Icons.OPEN_IN_NEW, url=link))
    controls += [
        key,
        unlock,
        message,
        remove,
        ft.TextButton("Back", icon=ft.Icons.ARROW_BACK, on_click=lambda _e: host.show_main()),
    ]
    fill()
    return ft.Container(
        content=ft.Column(controls, spacing=16, scroll=ft.ScrollMode.AUTO),
        padding=24,
        expand=True,
    )
