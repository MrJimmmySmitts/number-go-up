"""A tab of the bottom bar that holds one screen or several, with a switch between them.

Write, Plan and Play each hold two screens (:mod:`numbergoup.ui_mobile.views.places`);
a switch at the top picks one, and the tab remembers it. A screen the full version
unlocks is shown view only, under its banner, until it's unlocked.
"""

from __future__ import annotations

import flet as ft

from numbergoup.design import SPACE_L, SPACE_S
from numbergoup.ui_mobile.views.host import ScreenHost, Tab
from numbergoup.ui_mobile.views.licence_view import view_only
from numbergoup.ui_mobile.views.places import FULL_VERSION, NAMES


class TabGroup:
    """The screens of one tab, by place; :meth:`refresh` redraws the one showing."""

    def __init__(self, host: ScreenHost, screens: dict[str, Tab]) -> None:
        """Hold ``screens`` (in order), showing the first."""
        self.host = host
        self.screens = screens
        self.place = next(iter(screens))
        self.switch = ft.SegmentedButton(
            segments=[ft.Segment(value=place, label=NAMES[place]) for place in screens],
            selected=[self.place],
            show_selected_icon=False,
        )
        self.switch.on_change = lambda _e: self.show(self.switch.selected[0])
        self.holder = ft.Container(expand=True)
        self._view_only: dict[str, ft.Control] = {}
        parts: list[ft.Control] = [self.holder]
        if len(screens) > 1:
            top = ft.Container(
                self.switch,
                padding=ft.Padding.only(left=SPACE_L, right=SPACE_L, top=SPACE_S),
                alignment=ft.Alignment.CENTER,
            )
            parts.insert(0, top)
        self.control = ft.Column(parts, expand=True, spacing=0)

    @property
    def showing(self) -> Tab:
        """The screen showing."""
        return self.screens[self.place]

    def choose(self, place: str) -> None:
        """Make ``place`` the screen this tab shows next (one of its own; else nothing changes)."""
        if place in self.screens:
            self.place = place
            self.switch.selected = [place]

    def show(self, place: str) -> None:
        """Show the screen at ``place`` now (one of this tab's)."""
        self.choose(place)
        self.refresh()

    def refresh(self) -> None:
        """Put the screen showing in (view only if it's locked), and redraw it."""
        screen = self.showing
        feature = FULL_VERSION.get(self.place)
        if feature is not None and feature in self.host.companion.locked_features():
            if self.place not in self._view_only:  # (made once, so a redraw sends nothing)
                self._view_only[self.place] = view_only(self.host, feature, screen.control)
            content = self._view_only[self.place]
        else:
            self._view_only.pop(self.place, None)
            content = screen.control
        if self.holder.content is not content:
            self.holder.content = content
        screen.refresh()
