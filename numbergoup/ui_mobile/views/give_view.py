"""Adding the open profile to a computer: type the code the computer shows."""

from __future__ import annotations

import flet as ft

from numbergoup.ui_mobile.views.code_entry import CodeEntry, code_screen
from numbergoup.ui_mobile.views.host import ScreenHost


def give_screen(host: ScreenHost) -> ft.Control:
    """Return the screen that gives a computer a copy of the open profile."""

    def done(computer: str) -> None:
        host.show_main()
        host.toast(
            f"Added to {computer}. Unlock it there with the same password; while it's"
            " open there, this phone syncs with it."
        )

    return code_screen(
        host,
        CodeEntry(
            title="Add to a computer",
            steps="1. Install Number Go Up on the computer (it's free) and open it.\n"
            "2. On its list of profiles, choose Add a profile from a phone.\n"
            "3. Make sure this phone is on the same Wi-Fi, and type the code it shows."
            " Each code works once, for 5 minutes.",
            action="Add",
            icon=ft.Icons.COMPUTER,
            run=host.companion.give,
            done=done,
            back=host.show_main,
        ),
    )
