"""The Main Quest's card on the phone's Bounty Board: the stage it's on, a step at a time.

The board shows it above the Dailies and Weeklies while there's a Main Quest, as
the desktop's first column does: its title and progress, the stage it's on, and
that stage's steps still to do, each with **Done**, which ticks it off with the
quest's reward. The Quest Board tab picks which quest is the Main Quest.
"""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from numbergoup.design import CORNER_M, CORNER_XS, LABEL_SMALL, SPACE_M, SPACE_S, SPACE_XS, roles
from numbergoup.domain.progress import Outcome
from numbergoup.domain.quest_board import QuestState, Step
from numbergoup.ui_mobile.views.host import ScreenHost
from numbergoup.wording.quest_board import MAIN_QUEST, share_text, stage_text, step_xp, told

TIP = "The Main Quest's stage you're on: the road is long, today asks only the next step"


def main_quest_card(host: ScreenHost, state: QuestState, done: Callable[[], None]) -> ft.Control:
    """Return the Main Quest's card for ``state``; ``done`` redraws the screen after **Done**."""
    colours = host.colours
    accent = roles(colours).accent_text
    stage = state.current_stage
    lines: list[ft.Control] = [
        ft.Text(
            f"⚔ {MAIN_QUEST.upper()} · {state.quest.title}",
            size=LABEL_SMALL.size,
            color=accent,
            weight=ft.FontWeight.W_700,
            max_lines=1,
        ),
        ft.ProgressBar(
            value=state.fraction,
            color=accent,
            bgcolor=colours.track,
            bar_height=8,
            border_radius=CORNER_XS,
            tooltip=share_text(state),
        ),
        ft.Text(
            f"{share_text(state)} · every step done" if stage is None else stage_text(stage),
            size=12,
            color=colours.muted,
        ),
    ]
    if stage is not None:
        lines += [_step_row(host, step, done) for step in stage.steps if step.done is None]
    return ft.Container(
        content=ft.Column(lines, spacing=SPACE_S, tight=True),
        padding=SPACE_M,
        border_radius=CORNER_M,
        bgcolor=colours.surface,
        border=ft.Border.all(1, accent),
        tooltip=TIP,
    )


def _step_row(host: ScreenHost, step: Step, done: Callable[[], None]) -> ft.Control:
    """Return one step still to do, with **Done**."""
    title = f"⚑ {step.title}" if step.gate else step.title
    return ft.Row(
        [
            ft.Column(
                [
                    ft.Text(title, weight=ft.FontWeight.W_600),
                    *(
                        [ft.Text(step.details, size=12, max_lines=2, color=host.colours.muted)]
                        if step.details
                        else []
                    ),
                ],
                spacing=SPACE_XS,
                tight=True,
                expand=True,
            ),
            ft.FilledButton(
                f"Done +{step_xp(step)}",
                on_click=lambda _e: _tick(host, step, done),
                data="main-quest",
                tooltip="Tick it off",
            ),
        ]
    )


def _tick(host: ScreenHost, step: Step, done: Callable[[], None]) -> None:
    earned: list[Outcome] = []
    if host.attempt(lambda: earned.append(host.companion.tick_step(step.id))):
        host.sounds.reward(earned[0])
        host.toast(told(step.title, earned[0]))
    done()
