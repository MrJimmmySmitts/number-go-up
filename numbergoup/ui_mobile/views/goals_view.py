"""The Coffers tab's Goals: a card for each goal, then what this month leaves free to grow.

A card shows the goal's name, its share saved, a bar and its figures; **+ Add**
puts money towards it, and tapping the card changes or deletes it. Under the
cards: the month's money in, out and to goals, **Free to grow**, **Send to goal**
(pick a goal, then how much, starting from all that's free) and **+ Income** and
**+ Expense**.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date

import flet as ft

from numbergoup.design import BODY_MEDIUM, CORNER_M, SPACE_M, SPACE_S, roles
from numbergoup.domain.budget import Flow
from numbergoup.domain.goals import Goal, GoalProgress, Growth
from numbergoup.domain.money import format_amount
from numbergoup.ui_mobile.views.budget_forms import GROWTH, GoalForm, MoneyForm, TowardsForm
from numbergoup.ui_mobile.views.host import ScreenHost
from numbergoup.ui_mobile.views.row_motion import Fresh
from numbergoup.wording.budget import NO_GOALS, goal_figures, growth_figures, share_text

FREE_TO_GROW = "Free to grow"


class GoalsPart:
    """The goals and the month's growth, drawn into the Coffers tab."""

    def __init__(self, host: ScreenHost, redraw: Callable[[], None], fresh: Fresh) -> None:
        """Draw from ``host``'s profile; ``redraw`` redraws the tab after a change.

        ``fresh`` has a goal saved arrive lit, and one deleted leave.
        """
        self.host = host
        self.redraw = redraw
        self.fresh = fresh
        self.goals: list[GoalProgress] = []
        self.growth: Growth | None = None
        self.chooser: ft.AlertDialog | None = None

    def controls(self) -> list[ft.Control]:
        """Return the cards (or how to start) and the month's growth."""
        companion = self.host.companion
        self.goals, self.growth = companion.goals(), companion.growth()
        today = companion.day_today()
        cards = [self.fresh.row(("goal", p.goal.id), self._card(p, today)) for p in self.goals]
        new_goal = ft.FilledButton(
            "New goal", icon=ft.Icons.ADD, on_click=lambda _e: self.new_goal()
        )
        empty = [ft.Text(NO_GOALS, color=self.host.colours.muted)]
        growth = self.fresh.row(GROWTH, self._growth(self.growth))
        return [*(cards or empty), new_goal, growth]

    def _card(self, progress: GoalProgress, today: date) -> ft.Control:
        colours = self.host.colours
        goal = progress.goal
        colour = colours.green if progress.reached else roles(colours).accent_text
        return ft.Container(
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Text(goal.name, weight=ft.FontWeight.W_600, size=16, expand=True),
                            ft.Text(
                                share_text(progress), color=colour, weight=ft.FontWeight.W_700
                            ),
                            ft.FilledTonalButton(
                                "+ Add", height=34, on_click=lambda _e, g=goal: self.add_to(g)
                            ),
                        ]
                    ),
                    ft.ProgressBar(
                        value=progress.share,
                        color=colour,
                        bgcolor=colours.track,
                        bar_height=8,
                        border_radius=4,
                    ),
                    ft.Text(goal_figures(progress, today), size=12, color=colours.muted),
                ],
                spacing=8,
            ),
            padding=SPACE_M,
            border_radius=CORNER_M,
            bgcolor=colours.surface,
            border=ft.Border.all(1, colours.green if progress.reached else colours.border),
            on_click=lambda _e, g=goal: self.change(g),
            data=goal.id,
        )

    def _growth(self, growth: Growth) -> ft.Control:
        colours = self.host.colours
        any_goal = any(not p.reached for p in self.goals)
        send = ft.FilledButton(
            "Send to goal",
            icon=ft.Icons.SAVINGS,
            on_click=lambda _e: self.send(),
            disabled=not (any_goal and growth.free > 0),
        )
        return ft.Container(
            content=ft.Column(
                [
                    ft.Text(
                        f"{growth.first:%B}".upper(),
                        size=11,
                        color=colours.muted,
                        weight=ft.FontWeight.W_700,
                    ),
                    ft.Text(growth_figures(growth), size=12, color=colours.muted),
                    ft.Row(
                        [
                            ft.Text(FREE_TO_GROW, size=BODY_MEDIUM.size),
                            ft.Text(
                                format_amount(growth.free),
                                size=24,
                                weight=ft.FontWeight.W_700,
                                color=colours.red if growth.free < 0 else colours.text,
                            ),
                        ],
                        vertical_alignment=ft.CrossAxisAlignment.END,
                    ),
                    ft.Row(
                        [
                            send,
                            ft.OutlinedButton(
                                "+ Income", on_click=lambda _e: self.record(Flow.INCOME)
                            ),
                            ft.OutlinedButton(
                                "+ Expense", on_click=lambda _e: self.record(Flow.SPENDING)
                            ),
                        ],
                        wrap=True,
                        spacing=8,
                        run_spacing=8,
                    ),
                ],
                spacing=SPACE_S,
            ),
            padding=SPACE_M,
            border_radius=CORNER_M,
            bgcolor=colours.primary_soft,
        )

    # ----- actions -----

    def new_goal(self) -> None:
        """Open the form for a new goal."""
        GoalForm(self.host, self.redraw, fresh=self.fresh).show()

    def change(self, goal: Goal) -> None:
        """Open the form for changing or deleting ``goal``."""
        GoalForm(self.host, self.redraw, goal, fresh=self.fresh).show()

    def add_to(self, goal: Goal, suggested: int = 0) -> None:
        """Ask how much to put towards ``goal``."""
        TowardsForm(self.host, goal, self.redraw, suggested, fresh=self.fresh).show()

    def send(self) -> None:
        """Offer the goals not yet reached; the one picked gets what's free."""
        free = self.growth.free if self.growth else 0
        choices: list[ft.Control] = [
            ft.ListTile(
                title=ft.Text(p.goal.name), on_click=lambda _e, g=p.goal: self.sent(g, free)
            )
            for p in self.goals
            if not p.reached
        ]
        self.chooser = ft.AlertDialog(
            title=ft.Text("Send to which goal?"),
            content=ft.Column(choices, tight=True, spacing=0),
            actions=[ft.TextButton("Cancel", on_click=lambda _e: self._close_chooser())],
        )
        self.host.page.show_dialog(self.chooser)

    def sent(self, goal: Goal, free: int) -> None:
        """Close the choice and ask how much to put towards ``goal``, starting from ``free``."""
        self._close_chooser()
        self.add_to(goal, free)

    def _close_chooser(self) -> None:
        if self.chooser is not None:
            self.chooser.open = False
            self.host.page.update()

    def record(self, flow: Flow) -> None:
        """Open the form for money in or out."""
        MoneyForm(self.host, flow, self.redraw, fresh=self.fresh).show()
