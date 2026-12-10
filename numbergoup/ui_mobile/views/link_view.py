"""Linking this phone to a computer: type the code the computer shows."""

from __future__ import annotations

import flet as ft

from numbergoup.profiles import Profile
from numbergoup.ui_mobile.views.code_entry import CodeEntry, code_screen
from numbergoup.ui_mobile.views.host import ScreenHost


def link_screen(host: ScreenHost) -> ft.Control:
    """Return the pairing screen."""

    def done(profile: Profile) -> None:
        host.show_login(
            f"{profile.name} is on this phone now. Unlock it with the same password as on"
            " the computer.",
            profile.id,
        )

    return code_screen(
        host,
        CodeEntry(
            title="Link to a computer",
            steps="1. On the computer, open Number Go Up and choose Link a phone.\n"
            "2. Make sure this phone is on the same Wi-Fi.\n"
            "3. Type the code it shows. Each code works once, for 5 minutes.",
            action="Link",
            icon=ft.Icons.LINK,
            run=host.companion.pair,
            done=done,
            back=host.show_login,
        ),
    )
