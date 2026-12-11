"""The Main Quest's card on the phone's Town Square: its next step, with **Done**.

The daily view shows it first, so a big job moves a step at a time among the
everyday tasks. **Done** ticks the step off with the quest's reward; the Quest
Board tab picks which quest is the Main Quest.
"""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from numbergoup.design import CORNER_M, SPACE_M, SPACE_XS, roles
from numbergoup.domain.progress import Outcome
from numbergoup.domain.quest_board import Step
from numbergoup.ui_mobile.views.host import ScreenHost
from numbergoup.wording.quest_board import FINISHED, MAIN_QUEST, share_text, step_xp


def main_quest_card(host: ScreenHost, done: Callable[[], None]) -> ft.Control | None:
    """Return the Main Quest's card, or ``None`` if there's no step of one to show.

    ``done`` is called after **Done** (to redraw the screen).
    """
    state = host.companion.main_quest()
    step = state.next_step if state is not None else None
    if state is None or step is None:
        return None
    colours = host.colours
    accent = roles(colours).accent_text
    return ft.Container(
        content=ft.Row(
            [
                ft.Column(
                    [
                        ft.Text(
                            f"⚔ {MAIN_QUEST.upper()} · {state.quest.title} · {share_text(state)}",
                            size=11,
                            color=accent,
                            weight=ft.FontWeight.W_700,
                            max_lines=1,
                        ),
                        ft.Text(step.title, weight=ft.FontWeight.W_600),
                    ],
                    spacing=SPACE_XS,
                    tight=True,
                    expand=True,
                ),
                ft.FilledButton(
                    f"Done +{step_xp(step)}",
                    on_click=lambda _e: _tick(host, step, done),
                    data="main-quest",
                ),
            ]
        ),
        padding=SPACE_M,
        border_radius=CORNER_M,
        bgcolor=colours.surface,
        border=ft.Border.all(1, accent),
        tooltip="The Main Quest's next step: the road is long, today asks only this",
    )


def _tick(host: ScreenHost, step: Step, done: Callable[[], None]) -> None:
    earned: list[Outcome] = []
    if host.attempt(lambda: earned.append(host.companion.tick_step(step.id))):
        outcome = earned[0]
        host.sounds.reward(outcome)
        said = f"{step.title}: +{outcome.xp} XP"
        if outcome.quest_milestone is not None:
            said += f". {FINISHED[outcome.quest_milestone]}"
        host.toast(said)
    done()
