"""The Today screen: level and XP, today's journal, quick add, and tasks to hold."""

from __future__ import annotations

import flet as ft

from numbergoup.domain.progress import Outcome
from numbergoup.palette import rarity_colour
from numbergoup.ui_mobile.today import Today, TodayTask
from numbergoup.ui_mobile.views.hold import hold_row
from numbergoup.ui_mobile.views.host import ScreenHost


def outcome_text(item: TodayTask, outcome: Outcome) -> str:
    """Return the message after completing a task, such as ``+40 XP · Level 8!``."""
    xp = sum(outcome.awards.values())
    message = f"{item.title}: +{xp} XP"
    if outcome.character_level_up:
        message += f"  ·  Level {outcome.character_level_up}!"
    elif outcome.skill_level_ups:
        skill, level = outcome.skill_level_ups[0]
        message += f"  ·  {skill.label} {level}!"
    return message


def summary_text(today: Today) -> str:
    """Return the line under the level bar."""
    parts = [f"{today.into:,} / {today.needed:,} XP"]
    if today.done_count or today.xp_today:
        parts.append(f"{today.done_count} done today, +{today.xp_today:,} XP")
    if today.streak:
        parts.append(f"▲ {today.streak}-day streak")
    return "  ·  ".join(parts)


class TodayScreen:
    """The Today tab; :meth:`refresh` redraws it from the open profile."""

    def __init__(self, host: ScreenHost) -> None:
        """Build the (empty) screen; call :meth:`refresh` to fill it."""
        self.host = host
        self.list = ft.ListView(expand=True, spacing=10, padding=16)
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
        today = self.host.companion.today()
        colours = self.host.colours
        controls: list[ft.Control] = [self._character(today)]
        controls.append(self._journal(today))
        controls.append(self.add_field)
        for heading, items in (("Duties today", today.duties), ("Daily", today.daily)):
            if items:
                controls.append(_heading(heading, colours.muted))
                controls += [
                    hold_row(
                        self.host.page,
                        item,
                        colours,
                        self._complete,
                        self._too_soon,
                        on_press=self._charge,
                        on_let_go=self.host.sounds.stop,
                    )
                    for item in items
                ]
        if not today.duties and not today.daily:
            controls.append(ft.Text("Everything's done for today.", color=colours.muted))
        if today.done:
            controls.append(_heading("Done today", colours.muted))
            controls += [self._done_row(item) for item in today.done]
        self.list.controls = controls
        self.host.page.update()

    # ----- parts -----

    def _character(self, today: Today) -> ft.Control:
        colours = self.host.colours
        return ft.Container(
            content=ft.Column(
                [
                    ft.Text(
                        f"Level {today.level}  ·  {today.title}",
                        size=20,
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
                spacing=6,
            ),
            padding=14,
            border_radius=14,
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
        else:
            self.host.sounds.stop()
        self.refresh()

    def _too_soon(self) -> None:
        self.host.toast("Keep holding until the ring fills.")

    def _undo(self, item: TodayTask) -> None:
        if self.host.attempt(lambda: self.host.companion.undo(item.task_id)):
            self.host.sounds.play("undo")
            self.host.toast(f"Undone: {item.title}")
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


def _heading(text: str, colour: str) -> ft.Control:
    return ft.Text(text.upper(), size=11, weight=ft.FontWeight.W_700, color=colour)
