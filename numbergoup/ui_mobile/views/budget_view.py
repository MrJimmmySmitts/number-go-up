"""The Coffers tab: savings goals first, and the money in and out a tap away.

A Goals / Money switch at the top turns between
:class:`~numbergoup.ui_mobile.views.goals_view.GoalsPart` (goals, and what the
month leaves free to grow) and
:class:`~numbergoup.ui_mobile.views.money_view.MoneyPart` (the month against
the plan, its entries, and the plan), as the desktop's panel does.
"""

from __future__ import annotations

import flet as ft

from numbergoup.design import SPACE_S
from numbergoup.ui_mobile.views.goals_view import GoalsPart
from numbergoup.ui_mobile.views.host import ScreenHost
from numbergoup.ui_mobile.views.money_view import MoneyPart
from numbergoup.ui_mobile.views.row_motion import Fresh
from numbergoup.ui_mobile.views.steady_rows import SteadyRows

TITLE = "Coffers"  # the tab's label: "The Coffers" is too long for six tabs
GOALS, MONEY = "goals", "money"


class BudgetScreen:
    """The Coffers tab; :meth:`refresh` redraws it from the open profile."""

    def __init__(self, host: ScreenHost) -> None:
        """Build the (empty) screen, on the goals."""
        self.host = host
        self.view = GOALS
        self.fresh = Fresh(
            host
        )  # (a goal, entry or category saved arrives lit; one deleted leaves)
        self.goals = GoalsPart(host, self.refresh, self.fresh)
        self.money = MoneyPart(host, self.refresh, self.fresh)
        self.list = ft.ListView(expand=True, spacing=SPACE_S, padding=16)
        self.rows = SteadyRows(self.list)  # (a redraw sends only what changed)
        self.control = self.list

    def refresh(self) -> None:
        """Redraw the view showing."""
        switch = ft.SegmentedButton(
            segments=[
                ft.Segment(value=GOALS, label="Goals"),
                ft.Segment(value=MONEY, label="Money"),
            ],
            selected=[self.view],
            show_selected_icon=False,
        )
        switch.on_change = lambda _e: self.show_view(switch.selected[0])
        part = self.money if self.view == MONEY else self.goals
        self.rows.show([switch, *part.controls()])
        self.host.page.update()

    def show_view(self, view: str) -> None:
        """Show the goals or the money."""
        self.view = MONEY if view == MONEY else GOALS
        self.refresh()
