"""The Side Quests tab: the games as cards, as the desktop's Side Quests panel has them.

Each card shows the game's icon, name, what it's about and its record (the
Greenhouse, what's growing), and has Play. The words come from
:mod:`numbergoup.wording`, as on the desktop.
"""

from __future__ import annotations

import flet as ft
from greenhouse.words import note as greenhouse_note

from numbergoup.design import BODY_LARGE, CORNER_M, SPACE_M, SPACE_S, SPACE_XS, TITLE_LARGE
from numbergoup.games.cabinets import Cabinet
from numbergoup.shelf import built
from numbergoup.ui_mobile.quests import SideQuests
from numbergoup.ui_mobile.views.host import ScreenHost
from numbergoup.ui_mobile.views.pictures import picture
from numbergoup.wording.arcade import GAME_ICONS, GAME_PICTURES, record_note

TITLE = "Side Quests"
SUBTITLE = "Games, for fun between tasks."


class SideQuestsScreen:
    """The Side Quests tab; :meth:`refresh` redraws it from the open profile."""

    def __init__(self, host: ScreenHost) -> None:
        """Build the (empty) screen; call :meth:`refresh` to fill it."""
        self.host = host
        self.control = ft.ListView(expand=True, spacing=SPACE_S, padding=16)

    def refresh(self) -> None:
        """Redraw everything from the open profile."""
        quests = self.host.companion.side_quests()
        self.control.controls = [
            ft.Text(TITLE, size=TITLE_LARGE.size, weight=ft.FontWeight.W_700),
            ft.Text(SUBTITLE, size=12, color=self.host.colours.muted),
            *(self._game(cabinet, quests) for cabinet in Cabinet),
        ]
        self.host.page.update()

    def _game(self, cabinet: Cabinet, quests: SideQuests) -> ft.Control:
        colours = self.host.colours
        shed = cabinet is Cabinet.SHED
        note = greenhouse_note(quests.shed) if shed else record_note(quests.scores, cabinet)
        words = ft.Column(
            [
                _title(cabinet),
                ft.Text(cabinet.blurb, size=12, color=colours.muted),
                ft.Text(note, size=11, color=colours.muted),
            ],
            spacing=SPACE_XS,
            expand=True,
        )
        play = ft.FilledButton(
            "Play",
            disabled=not built(cabinet),
            on_click=lambda _e, chosen=cabinet: self.host.show_game(chosen),
        )
        return ft.Container(
            content=ft.Row([words, play], vertical_alignment=ft.CrossAxisAlignment.CENTER),
            padding=SPACE_M,
            border_radius=CORNER_M,
            bgcolor=colours.surface,
            border=ft.Border.all(1, colours.border),
        )


def _title(cabinet: Cabinet) -> ft.Control:
    """Return a game's name after its icon: its own picture if it has one, else its character."""
    name = ft.Text(cabinet.label, size=BODY_LARGE.size, weight=ft.FontWeight.W_600)
    if cabinet not in GAME_PICTURES:
        return ft.Text(
            f"{GAME_ICONS[cabinet]} {cabinet.label}",
            size=BODY_LARGE.size,
            weight=ft.FontWeight.W_600,
        )
    icon = picture(GAME_PICTURES[cabinet], BODY_LARGE.size * 1.5)
    return ft.Row([icon, name], spacing=SPACE_XS, tight=True)
