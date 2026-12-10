"""The Town Square tab: level and XP, today's journal, quick add, and the Adventurer's Board.

The board has the desktop's Daily / Weekly / Challenges switch, and the phone
remembers its view on its own. Tasks that can be done now are held to complete;
a weekly duty due another day is shown with its badge, as on the desktop. Done
today stays at the foot, with Undo.
"""

from __future__ import annotations

import flet as ft
from sketchkit.palette import Palette

from numbergoup.design import CORNER_M, SPACE_M, SPACE_S, TITLE_LARGE, TITLE_SMALL, roles
from numbergoup.domain.progress import Outcome
from numbergoup.palette import rarity_colour
from numbergoup.ui_mobile.board import DAILY, WEEKLY, WeekDuty
from numbergoup.ui_mobile.today import Today, TodayTask
from numbergoup.ui_mobile.views.board_view import (
    ALL_DONE_DUTIES,
    NO_CHALLENGES,
    NO_DUTIES,
    badge,
    badge_colour,
    new_set_button,
    view_switch,
    waiting_row,
)
from numbergoup.ui_mobile.views.emblems import stat_chips
from numbergoup.ui_mobile.views.hold import hold_row
from numbergoup.ui_mobile.views.host import ScreenHost
from numbergoup.wording.coin import coin_text

TITLE = "Town Square"
ALL_DONE_DAILY = "Everything's done for today."


def outcome_text(item: TodayTask, outcome: Outcome) -> str:
    """Return the message after completing a task, such as ``Run: +40 XP · +🪙 4``."""
    message = f"{item.title}: +{outcome.xp} XP"
    if outcome.coin:
        message += f"  ·  +{coin_text(outcome.coin)}"
    if outcome.character_level_up:
        message += f"  ·  Level {outcome.character_level_up}!"
    return message


def summary_text(today: Today) -> str:
    """Return the line under the level bar."""
    parts = [f"{today.into:,} / {today.needed:,} XP"]
    if today.done_count or today.xp_today:
        parts.append(f"{today.done_count} done today, +{today.xp_today:,} XP")
    if today.streak:
        parts.append(f"▲ {today.streak}-day streak")
    return "  ·  ".join(parts)


class TownSquareScreen:
    """The Town Square tab; :meth:`refresh` redraws it from the open profile."""

    def __init__(self, host: ScreenHost) -> None:
        """Build the (empty) screen; call :meth:`refresh` to fill it."""
        self.host = host
        self.list = ft.ListView(expand=True, spacing=SPACE_S, padding=16)
        self.journal_field = ft.TextField(
            hint_text="Add to today's journal", dense=True,
            capitalization=ft.TextCapitalization.SENTENCES, on_submit=self._add_journal,
        )  # fmt: skip
        self.add_field = ft.TextField(
            hint_text="Add a task", dense=True, prefix_icon=ft.Icons.ADD,
            capitalization=ft.TextCapitalization.SENTENCES, on_submit=self._quick_add,
        )  # fmt: skip
        self.control = self.list

    def refresh(self) -> None:
        """Redraw everything from the open profile."""
        companion = self.host.companion
        today = companion.today()
        view = companion.board_view()
        controls: list[ft.Control] = [
            self._character(today),
            self._journal(today),
            self.add_field,
            view_switch(view, self._choose),
        ]
        if view == DAILY:
            controls += self._daily(today)
        elif view == WEEKLY:
            controls += self._weekly()
        else:
            controls += self._challenges()
        if today.done:
            controls.append(_heading("Done today", self.host.colours))
            controls += [self._done_row(item) for item in today.done]
        self.list.controls = controls
        self.host.page.update()

    # ----- the board's views -----

    def _daily(self, today: Today) -> list[ft.Control]:
        if not today.duties and not today.daily:
            return [self._note(ALL_DONE_DAILY)]
        controls: list[ft.Control] = []
        for heading, items in (("Duties today", today.duties), ("Daily", today.daily)):
            if items:
                controls.append(_heading(heading, self.host.colours))
                controls += [self._held(item) for item in items]
        return controls

    def _weekly(self) -> list[ft.Control]:
        board = self.host.companion.board()
        if not board.week:
            return [self._note(ALL_DONE_DUTIES if board.any_duties else NO_DUTIES)]
        return [self._duty(duty) for duty in board.week]

    def _challenges(self) -> list[ft.Control]:
        board = self.host.companion.board()
        rows = [self._held(item) for item in board.challenges]
        return [*(rows or [self._note(NO_CHALLENGES)]), new_set_button(self._new_set)]

    def _duty(self, duty: WeekDuty) -> ft.Control:
        colours = self.host.colours
        if duty.due:
            return waiting_row(duty, colours, self._not_yet)
        return ft.Column(
            [badge(duty.badge, badge_colour(duty, colours)), self._held(duty.task)], spacing=4
        )

    def _held(self, item: TodayTask) -> ft.Control:
        return hold_row(
            self.host.page,
            item,
            self.host.colours,
            self._complete,
            self._too_soon,
            on_press=self._charge,
            on_let_go=self.host.sounds.stop,
            motion=self.host.motion,
        )

    def _note(self, text: str) -> ft.Control:
        return ft.Text(text, color=self.host.colours.muted)

    # ----- parts -----

    def _character(self, today: Today) -> ft.Control:
        colours = self.host.colours
        return ft.Container(
            content=ft.Column(
                [
                    ft.Text(
                        f"Level {today.level}  ·  {today.title}",
                        size=TITLE_LARGE.size,
                        weight=ft.FontWeight.W_700,
                    ),
                    ft.ProgressBar(
                        value=today.fraction,
                        color=colours.primary,
                        bgcolor=colours.track,
                        bar_height=8,
                        border_radius=4,
                    ),
                    ft.Text(summary_text(today), size=12, color=colours.muted),
                    *([stat_chips(today.stats, colours)] if today.stats else []),
                ],
                spacing=8,
            ),
            padding=16,
            border_radius=16,
            bgcolor=colours.primary_soft,
        )

    def _journal(self, today: Today) -> ft.Control:
        colours = self.host.colours
        tier = today.journal_tier
        heading = f"Journal  ·  {tier.label}" if tier else "Journal"
        colour = rarity_colour(tier, colours) if tier else colours.muted
        bullets = [ft.Text(f"•  {text}", size=14) for text in today.journal]
        return ft.Container(
            content=ft.Column(
                [
                    ft.Text(heading, weight=ft.FontWeight.W_600, color=colour),
                    *bullets,
                    self.journal_field,
                ],
                spacing=SPACE_S,
            ),
            padding=SPACE_M,
            border_radius=CORNER_M,
            bgcolor=colours.surface,
            border=ft.Border.all(1, colours.border),
        )

    def _done_row(self, item: TodayTask) -> ft.Control:
        colours = self.host.colours
        return ft.Row(
            [
                ft.Icon(ft.Icons.CHECK_CIRCLE, color=colours.green, size=22),
                ft.Text(item.title, color=colours.muted, expand=True),
                ft.TextButton("Undo", on_click=lambda _event: self._undo(item)),
            ],
        )

    # ----- actions -----

    def _charge(self, item: TodayTask) -> None:
        self.host.sounds.play(f"charge_{item.rarity.value}")

    def _complete(self, item: TodayTask) -> None:
        outcome: list[Outcome] = []
        if self.host.attempt(lambda: outcome.append(self.host.companion.complete(item.task_id))):
            self.host.sounds.play("level_up" if outcome[0].celebrated else "complete")
            self.host.toast(outcome_text(item, outcome[0]))
            self.host.show_coin()
        else:
            self.host.sounds.stop()
        self.refresh()

    def _choose(self, view: str) -> None:
        self.host.companion.set_board_view(view)
        self.refresh()

    def _new_set(self) -> None:
        if self.host.attempt(self.host.companion.new_challenges):
            self.host.toast("A new set of challenges.")
        self.refresh()

    def _not_yet(self, duty: WeekDuty) -> None:
        self.host.toast(f"{duty.task.title} {duty.due}.")

    def _too_soon(self) -> None:
        self.host.toast("Keep holding until the ring fills.")

    def _undo(self, item: TodayTask) -> None:
        if self.host.attempt(lambda: self.host.companion.undo(item.task_id)):
            self.host.sounds.play("undo")
            self.host.toast(f"Undone: {item.title}")
            self.host.show_coin()
        self.refresh()

    def _quick_add(self, _event: object = None) -> None:
        text = self.add_field.value
        if self.host.attempt(lambda: self.host.companion.quick_add(text)):
            self.add_field.value = ""
            self.host.toast("Added.")
            self.refresh()

    def _add_journal(self, _event: object = None) -> None:
        text = self.journal_field.value
        if self.host.attempt(lambda: self.host.companion.add_journal(text)):
            self.journal_field.value = ""
            self.refresh()


def _heading(text: str, colours: Palette) -> ft.Control:
    """Return a section's banner: its name in the highlight, over a line of it."""
    return ft.Container(
        content=ft.Text(
            text, size=TITLE_SMALL.size, weight=ft.FontWeight.W_600, color=colours.primary
        ),
        bgcolor=roles(colours).banner,
        border=ft.Border.only(bottom=ft.BorderSide(1, colours.primary)),
        border_radius=ft.BorderRadius.only(top_left=CORNER_M, top_right=CORNER_M),
        padding=ft.Padding.symmetric(horizontal=SPACE_M, vertical=SPACE_S),
    )
