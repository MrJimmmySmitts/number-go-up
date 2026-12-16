"""The Coffers tab's Money: a month against the plan, its entries, and the plan, as on the desktop.

**Month** shows what's left and each category's bar; **Entries** lists the
month's money, newest first, each tapped to change or delete it; **Plan** lists
the categories, each tapped to change or delete it, with **+ Category**. The
arrows turn the months, and **+ Money** adds an entry (on today, or on the
first of another month).
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date

import flet as ft

from numbergoup.design import CORNER_XS
from numbergoup.domain.budget import BudgetLine, Category, Entry, Flow, MonthBudget
from numbergoup.domain.calendar import month_start, shift_month
from numbergoup.domain.text import short_date
from numbergoup.ui_mobile.views.budget_forms import CategoryForm, EntryForm
from numbergoup.ui_mobile.views.host import ScreenHost
from numbergoup.ui_mobile.views.row_motion import Fresh
from numbergoup.wording.budget import (
    NO_ENTRIES,
    NO_PLAN,
    category_text,
    left_text,
    line_figures,
    signed_amount,
    totals_text,
)

MONTH, ENTRIES, PLAN = "month", "entries", "plan"
MONEY_VIEWS = {MONTH: "Month", ENTRIES: "Entries", PLAN: "Plan"}


class MoneyPart:
    """The money in and out, drawn into the Coffers tab."""

    def __init__(self, host: ScreenHost, redraw: Callable[[], None], fresh: Fresh) -> None:
        """Draw from ``host``'s profile; ``redraw`` redraws the tab after a change.

        ``fresh`` has an entry or category saved arrive lit, and one deleted leave.
        """
        self.host = host
        self.redraw = redraw
        self.fresh = fresh
        self.view = MONTH
        self.first: date | None = None  # this month until it's turned

    def month_first(self) -> date:
        """Return the first day of the month shown."""
        return self.first or month_start(self.host.companion.day_today())

    def controls(self) -> list[ft.Control]:
        """Return the month's stepper, the views' switch, then the view showing."""
        first = self.month_first()
        month = self.host.companion.budget_month(first)
        switch = ft.SegmentedButton(
            segments=[ft.Segment(value=key, label=label) for key, label in MONEY_VIEWS.items()],
            selected=[self.view],
            show_selected_icon=False,
        )
        switch.on_change = lambda _e: self.show_view(switch.selected[0])
        stepper = ft.Row(
            [
                ft.IconButton(
                    ft.Icons.CHEVRON_LEFT, tooltip="Last month", on_click=lambda _e: self.step(-1)
                ),
                ft.Text(
                    f"{first:%B %Y}",
                    weight=ft.FontWeight.W_600,
                    expand=True,
                    text_align=ft.TextAlign.CENTER,
                ),
                ft.IconButton(
                    ft.Icons.CHEVRON_RIGHT, tooltip="Next month", on_click=lambda _e: self.step(1)
                ),
                ft.TextButton("This month", on_click=lambda _e: self.go_this_month()),
            ]
        )
        if self.view == ENTRIES:
            body = self._entries(month)
        elif self.view == PLAN:
            body = self._plan()
        else:
            body = self._month(month)
        return [stepper, switch, *body]

    # ----- the views -----

    def _month(self, month: MonthBudget) -> list[ft.Control]:
        colours = self.host.colours
        left = ft.Text(
            left_text(month),
            size=22,
            weight=ft.FontWeight.W_700,
            color=colours.red if month.left < 0 else colours.text,
        )
        controls: list[ft.Control] = [
            left,
            ft.Text(totals_text(month), size=12, color=colours.muted),
        ]
        controls += [self._line(line) for line in month.lines] or [
            ft.Text(NO_PLAN, color=colours.muted)
        ]
        controls.append(self._add_button())
        return controls

    def _line(self, line: BudgetLine) -> ft.Control:
        colours = self.host.colours
        over = line.flow is Flow.SPENDING and line.left < 0
        colour = colours.green if line.flow is Flow.INCOME else colours.primary
        return ft.Column(
            [
                ft.Text(line.name, weight=ft.FontWeight.W_600),
                ft.ProgressBar(
                    value=min(line.share, 1.0),
                    color=colours.red if over else colour,
                    bgcolor=colours.track,
                    bar_height=6,
                    border_radius=CORNER_XS,
                ),
                ft.Text(line_figures(line), size=12, color=colours.muted),
            ],
            spacing=4,
        )

    def _entries(self, month: MonthBudget) -> list[ft.Control]:
        colours = self.host.colours
        rows: list[ft.Control] = [self._entry(entry) for entry in month.entries]
        return [*(rows or [ft.Text(NO_ENTRIES, color=colours.muted)]), self._add_button()]

    def _entry(self, entry: Entry) -> ft.Control:
        colours = self.host.colours
        colour = colours.green if entry.flow is Flow.INCOME else colours.text
        subtitle = short_date(entry.day) + (f" · {entry.note}" if entry.note else "")
        return self.fresh.row(
            ("entry", entry.id),
            ft.ListTile(
                title=ft.Text(entry.category),
                subtitle=ft.Text(subtitle, size=12, color=colours.muted),
                trailing=ft.Text(signed_amount(entry), color=colour, weight=ft.FontWeight.W_600),
                dense=True,
                on_click=lambda _e, it=entry: self.change_entry(it),
                data=entry.id,
            ),
        )

    def _plan(self) -> list[ft.Control]:
        colours = self.host.colours
        categories = self.host.companion.categories()
        controls: list[ft.Control] = []
        for flow in Flow:
            mine = [c for c in categories if c.flow is flow]
            if mine:
                controls.append(
                    ft.Text(
                        flow.label.upper(),
                        size=11,
                        color=colours.muted,
                        weight=ft.FontWeight.W_700,
                    )
                )
                controls += [self._category(category) for category in mine]
        if not controls:
            controls.append(ft.Text(NO_PLAN, color=colours.muted))
        controls.append(
            ft.FilledTonalButton(
                "+ Category", icon=ft.Icons.ADD, on_click=lambda _e: self.new_category()
            )
        )
        return controls

    def _category(self, category: Category) -> ft.Control:
        return self.fresh.row(
            ("category", category.id),
            ft.ListTile(
                title=ft.Text(category_text(category)),
                dense=True,
                on_click=lambda _e, it=category: self.change_category(it),
                data=category.id,
            ),
        )

    def _add_button(self) -> ft.Control:
        return ft.FilledTonalButton(
            "+ Money", icon=ft.Icons.ADD, on_click=lambda _e: self.new_entry()
        )

    # ----- moving about -----

    def show_view(self, view: str) -> None:
        """Show the Month, Entries or Plan."""
        self.view = view if view in MONEY_VIEWS else MONTH
        self.redraw()

    def step(self, months: int) -> None:
        """Turn the month back or on."""
        self.first = shift_month(self.month_first(), months)
        self.redraw()

    def go_this_month(self) -> None:
        """Turn to this month."""
        self.first = None
        self.redraw()

    # ----- changing -----

    def new_entry(self) -> None:
        """Open the form for money in or out: on today, or on the first of another month."""
        today = self.host.companion.day_today()
        first = self.month_first()
        day = today if month_start(today) == first else first
        EntryForm(self.host, day, self.redraw, fresh=self.fresh).show()

    def change_entry(self, entry: Entry) -> None:
        """Open the form for changing or deleting ``entry``."""
        EntryForm(self.host, entry.day, self.redraw, entry, fresh=self.fresh).show()

    def new_category(self) -> None:
        """Open the form for planning a category."""
        CategoryForm(self.host, self.redraw, fresh=self.fresh).show()

    def change_category(self, category: Category) -> None:
        """Open the form for changing or deleting ``category``."""
        CategoryForm(self.host, self.redraw, category, fresh=self.fresh).show()
