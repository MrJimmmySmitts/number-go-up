"""The help button on a game's screen (a question mark in a circle), and its pop-up.

How to play isn't written under the game (where it takes room from the play
area): a circled question mark beside the game's buttons opens it in a pop-up,
a line each, and OK clears it.
"""

from __future__ import annotations

import flet as ft

from numbergoup.ui_mobile.views.host import ScreenHost


def help_button(host: ScreenHost, title: str, lines: tuple[str, ...]) -> ft.IconButton:
    """Return the button that shows how to play: ``title``, then ``lines``."""
    return ft.IconButton(
        ft.Icons.HELP_OUTLINE,
        tooltip="How to play",
        on_click=lambda _e: show_help(host, title, lines),
    )


def show_help(host: ScreenHost, title: str, lines: tuple[str, ...]) -> ft.AlertDialog:
    """Pop up how to play, until OK is tapped; return the pop-up."""
    page = host.page
    dialog = ft.AlertDialog(
        title=ft.Text(title),
        content=ft.Column([ft.Text(line, size=14) for line in lines], tight=True, spacing=10),
        actions=[ft.TextButton("OK", on_click=lambda _e: page.pop_dialog())],
    )
    page.show_dialog(dialog)
    return dialog
