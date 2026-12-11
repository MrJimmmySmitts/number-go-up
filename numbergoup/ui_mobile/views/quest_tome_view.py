"""The Quest Tome on the phone's Quest Board tab: the ready-made quests, each with **Add**."""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from numbergoup.design import CORNER_M, SPACE_M, SPACE_XS
from numbergoup.quest_tome import TomeQuest, tome
from numbergoup.ui_mobile.views.host import ScreenHost
from numbergoup.wording.quest_board import TOME, TOME_HINT, plan_text


def tome_controls(
    host: ScreenHost, back: Callable[[], None], opened: Callable[[int], None]
) -> list[ft.Control]:
    """Return the Tome's screen: the way ``back``, then each quest; ``opened`` gets one added."""
    colours = host.colours
    return [
        ft.TextButton("‹ All quests", on_click=lambda _e: back()),
        ft.Text(f"📜 {TOME}", size=22, weight=ft.FontWeight.W_700),
        ft.Text(TOME_HINT, color=colours.muted),
        *(_card(host, quest, opened) for quest in tome()),
    ]


def _card(host: ScreenHost, quest: TomeQuest, opened: Callable[[int], None]) -> ft.Control:
    colours = host.colours
    plan = quest.plan
    words: list[ft.Control] = [ft.Text(plan.title, weight=ft.FontWeight.W_600, size=16)]
    if plan.summary:
        words.append(ft.Text(plan.summary, size=12, color=colours.muted))
    words.append(ft.Text(plan_text(plan), size=12, color=colours.muted))
    return ft.Container(
        content=ft.Row(
            [
                ft.Column(words, spacing=SPACE_XS, tight=True, expand=True),
                ft.FilledButton(
                    "Add", on_click=lambda _e: _add(host, quest.key, opened), data=quest.key
                ),
            ]
        ),
        padding=SPACE_M,
        border_radius=CORNER_M,
        bgcolor=colours.surface,
        border=ft.Border.all(1, colours.border),
    )


def _add(host: ScreenHost, key: str, opened: Callable[[int], None]) -> None:
    added: list[int] = []
    if host.attempt(lambda: added.append(host.companion.add_from_tome(key).quest.id)):
        host.toast("Added: it's yours to change as you like.")
        opened(added[0])
