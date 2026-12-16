"""Which screen the phone app shows: login, linking, making or giving a profile, the tabs, a game.

:class:`Screens` is the part of the app that swaps what's on the page, with its
top and bottom bars: the profile screens have none, the open profile's six
tabs (Town Square, Calendar, Coffers, Quest Board, Side Quests, Records) have both (the full
version's tabs are view only until it's unlocked), and a game
has a back arrow to Side Quests. Leaving a game stops its clock. The top bar shows the coin there
is to spend, as the desktop's title bar does.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flet as ft

from numbergoup.design import BODY_LARGE, SPACE_XS
from numbergoup.domain.constants import APP_NAME
from numbergoup.domain.usage import VISITS
from numbergoup.games.cabinets import Cabinet
from numbergoup.licensing import Feature
from numbergoup.motion import MEDIUM_MS, SHORT_MS, duration, moves
from numbergoup.pictures import COIN
from numbergoup.remember import RememberedError
from numbergoup.shelf import built, phone_spec_for
from numbergoup.ui_mobile.views.app_parts.core import AppCore
from numbergoup.ui_mobile.views.budget_view import TITLE as BUDGET
from numbergoup.ui_mobile.views.budget_view import BudgetScreen
from numbergoup.ui_mobile.views.calendar_view import TITLE as CALENDAR
from numbergoup.ui_mobile.views.calendar_view import CalendarScreen
from numbergoup.ui_mobile.views.create_view import create_screen
from numbergoup.ui_mobile.views.game_view import game_screen
from numbergoup.ui_mobile.views.give_view import give_screen
from numbergoup.ui_mobile.views.licence_view import licence_screen, view_only
from numbergoup.ui_mobile.views.link_view import link_screen
from numbergoup.ui_mobile.views.login_view import login_screen
from numbergoup.ui_mobile.views.pictures import COIN_SCALE, picture
from numbergoup.ui_mobile.views.quest_board_view import QuestBoardScreen
from numbergoup.ui_mobile.views.quests_view import TITLE as SIDE_QUESTS
from numbergoup.ui_mobile.views.quests_view import SideQuestsScreen
from numbergoup.ui_mobile.views.records_view import RecordsScreen
from numbergoup.ui_mobile.views.shed_view import shed_screen
from numbergoup.ui_mobile.views.square_view import TITLE as TOWN_SQUARE
from numbergoup.ui_mobile.views.square_view import TownSquareScreen
from numbergoup.ui_mobile.views.theme_view import theme_screen
from numbergoup.wording.numbers import COUNTING_OFF, COUNTING_ON
from numbergoup.wording.quest_board import TITLE as QUEST_BOARD

QUESTS = 4  # the Side Quests tab
FULL_VERSION_TABS = {
    1: Feature.CALENDAR,
    2: Feature.COFFERS,
    3: Feature.QUEST_BOARD,
    QUESTS: Feature.GAMES,
}
"""The tabs the full version unlocks: view only until it's unlocked."""
COIN_TIP = "Coin: every finished task earns it"  # as on the desktop
COIN_POP = 1.25
"""How big the coin grows for a moment when it changes, at Full Animations."""


TABS = (
    (ft.Icons.HOLIDAY_VILLAGE_OUTLINED, ft.Icons.HOLIDAY_VILLAGE, "Square", TOWN_SQUARE),
    (ft.Icons.CALENDAR_MONTH_OUTLINED, ft.Icons.CALENDAR_MONTH, "Calendar", CALENDAR),
    (ft.Icons.SAVINGS_OUTLINED, ft.Icons.SAVINGS, "Coffers", BUDGET),
    (ft.Icons.ASSIGNMENT_OUTLINED, ft.Icons.ASSIGNMENT, "Quests", QUEST_BOARD),
    (ft.Icons.SPORTS_ESPORTS_OUTLINED, ft.Icons.SPORTS_ESPORTS, "Games", SIDE_QUESTS),
    (ft.Icons.EMOJI_EVENTS_OUTLINED, ft.Icons.EMOJI_EVENTS, "Records", "Records"),
)
"""The bottom bar's tabs, in order: (icon, selected icon, label, full name).

One short word each, so every label fits one line and the icons line up (two-word
names wrapped and pushed theirs off centre); the full name is the tooltip. The
icons are outlined, and filled when their tab is chosen, as Material 3 does.
"""


class Screens(AppCore):
    """The phone app's screens and bars (a part of it)."""

    if TYPE_CHECKING:  # what it uses from the app's other parts

        def _start_sounds(self) -> None:
            """Use the open profile's sound settings (``sound``)."""

        def _sound_button(self) -> ft.IconButton:
            """The top bar's sound button (``sound``)."""
            raise NotImplementedError

        def _start_syncing(self) -> None:
            """Sync now, then by itself (``syncing``)."""

        def sync(self) -> None:
            """Sync now, asked for (``syncing``)."""

        def lock(self) -> None:
            """Close the profile (the app itself)."""

        def about(self) -> None:
            """Show About (the app itself)."""

    def start(self) -> None:
        """Show the first screen: the open profile, else the login (or welcome) screen.

        A profile remembered on this phone opens by itself (in the background, while
        the login says so); if it can't, the login says why.
        """
        if self._companion.profile is not None:
            self.show_main()
            return
        remembered = self._companion.remember.profile()
        if remembered is None:
            self.show_login()
            return
        self.show_login(f"Opening {remembered.name}…", remembered.id)

        def opened(result: object) -> None:
            if result is True:
                self.show_main()
            elif isinstance(result, RememberedError):
                self.show_login(str(result), result.profile.id)
            else:
                self.show_login(profile_id=remembered.id)

        self.in_background(self._open_remembered, opened)

    def _open_remembered(self) -> bool | RememberedError:
        """Open the remembered profile, giving back the problem rather than raising it."""
        try:
            return self._companion.open_remembered()
        except RememberedError as error:
            return error

    def _show(self, control: ft.Control) -> None:
        if self._game is not None:  # (leaving a game stops its clock)
            self._game.stop()
            self._game = None
        shown = self._body.content
        if isinstance(shown, ft.Container) and shown.content is control:
            self._page.update()  # the same screen: it stays, and keeps its place
            return
        self._counter.count(VISITS)
        # A new screen gets a holder of its own that fades in. (Not Flet's
        # AnimatedSwitcher: it builds what it holds with a new key each time it
        # is redrawn, by a tap, a toast or the coin, and the list went back to
        # the top.)
        ms = duration(MEDIUM_MS, self._motion)
        fade = ft.Animation(ms, ft.AnimationCurve.EASE_OUT_CUBIC) if ms else None
        holder = ft.Container(control, expand=True, opacity=0 if ms else 1, animate_opacity=fade)
        self._body.content = holder
        if ms:
            self._page.update()  # shown clear first, then faded in
            holder.opacity = 1
        self._page.update()

    def _show_bare(self, control: ft.Control) -> None:
        """Show ``control`` with no top or bottom bar (the profile screens)."""
        self._page.appbar = None
        self._page.navigation_bar = None
        self._show(control)

    def show_login(self, message: str = "", profile_id: str = "") -> None:
        """Show the login screen with ``message``, ``profile_id`` chosen."""
        self._screens = []
        self._coin = None
        self._use_look()
        self._show_bare(login_screen(self, message, profile_id))

    def show_link(self) -> None:
        """Show the screen that links the phone to a computer."""
        self._show_bare(link_screen(self))

    def show_create(self) -> None:
        """Show the screen that makes a profile on this phone."""
        self._show_bare(create_screen(self))

    def show_give(self) -> None:
        """Show the screen that adds the open profile to a computer."""
        self._show_bare(give_screen(self))

    def show_licence(self) -> None:
        """Show the Full version screen, where a licence key is pasted."""
        self._show_bare(licence_screen(self))

    def show_theme(self) -> None:
        """Show the Theme screen, in this phone's theme as it is now."""
        self._use_look()
        self._show_bare(theme_screen(self))

    def show_main(self, tab: int = 0) -> None:
        """Show the main screens for the open profile, on tab ``tab``."""
        profile = self._companion.profile
        self._use_look()
        self._start_sounds()
        self._start_syncing()
        self._screens = [
            TownSquareScreen(self),
            CalendarScreen(self),
            BudgetScreen(self),
            QuestBoardScreen(self),
            SideQuestsScreen(self),
            RecordsScreen(self),
        ]
        counting = ft.PopupMenuItem(COUNTING_ON, checked=self._companion.counting)
        counting.on_click = lambda _e: self._toggle_counting(counting)
        self._counting_item = counting
        self._coin = ft.Text(
            "",
            tooltip=COIN_TIP,
            weight=ft.FontWeight.W_600,
            scale=1,
            animate_scale=duration(SHORT_MS, self._motion) or None,
            on_animation_end=self._coin_settled,
        )
        self._page.appbar = ft.AppBar(
            title=ft.Text(profile.name if profile else APP_NAME),
            actions=[
                ft.Row(
                    [picture(COIN, BODY_LARGE.size * COIN_SCALE), self._coin],
                    spacing=SPACE_XS,
                    tight=True,
                    tooltip=COIN_TIP,
                ),
                self._sound_button(),
                ft.IconButton(ft.Icons.SYNC, tooltip="Sync", on_click=lambda _e: self.sync()),
                ft.IconButton(ft.Icons.LOCK, tooltip="Lock", on_click=lambda _e: self.lock()),
                ft.PopupMenuButton(
                    items=[
                        ft.PopupMenuItem(
                            "Add to a computer",
                            icon=ft.Icons.COMPUTER,
                            on_click=lambda _e: self.show_give(),
                        ),
                        ft.PopupMenuItem(
                            "Full version",
                            icon=ft.Icons.STAR_OUTLINE,
                            on_click=lambda _e: self.show_licence(),
                        ),
                        ft.PopupMenuItem(
                            "Theme",
                            icon=ft.Icons.PALETTE_OUTLINED,
                            on_click=lambda _e: self.show_theme(),
                        ),
                        counting,
                        ft.PopupMenuItem(
                            "About", icon=ft.Icons.INFO_OUTLINE, on_click=lambda _e: self.about()
                        ),
                    ],
                    tooltip="More",
                ),
            ],
        )
        self._page.navigation_bar = ft.NavigationBar(
            destinations=[
                ft.NavigationBarDestination(
                    icon=outlined, selected_icon=filled, label=label, tooltip=name
                )
                for outlined, filled, label, name in TABS
            ],
            selected_index=tab,
            on_change=lambda event: self._tab(int(event.control.selected_index)),
        )
        self._tab(tab)

    def _toggle_counting(self, item: ft.PopupMenuItem) -> None:
        """Count what's done in the app, or stop (Count clicks ... in the top bar's More)."""
        on = not self._companion.counting
        if self.attempt(lambda: self._companion.set_counting(on)):
            item.checked = on
            self.toast("Counting what you do in the app." if on else COUNTING_OFF)
            self._redraw()

    def show_game(self, cabinet: Cabinet) -> None:
        """Open ``cabinet``'s game full screen; the back arrow returns to Side Quests."""
        if not built(cabinet):
            return
        self._page.navigation_bar = None
        self._page.appbar = ft.AppBar(
            leading=ft.IconButton(
                ft.Icons.ARROW_BACK,
                tooltip=SIDE_QUESTS,
                on_click=lambda _e: self.show_main(QUESTS),
            ),
            title=ft.Text(SIDE_QUESTS),
        )
        spec = phone_spec_for(cabinet)
        screen = game_screen(self, spec) if spec is not None else shed_screen(self)
        self._show(ft.Container(screen.control, padding=12, expand=True))
        self._game = screen
        screen.start()

    def _tab(self, index: int) -> None:
        if not 0 <= index < len(self._screens):
            return
        screen = self._screens[index]
        feature = FULL_VERSION_TABS.get(index)
        if feature is not None and feature in self._companion.locked_features():
            self._show(view_only(self, feature, screen.control))
        else:
            self._show(screen.control)
        self.show_coin()
        screen.refresh()

    def show_coin(self) -> None:
        """Show the coin there is to spend in the top bar (a task was done, or one came in)."""
        if self._coin is not None:
            text = f"{self._companion.coin():,}"  # beside the coin's picture
            grew = bool(self._coin.value) and text != self._coin.value
            self._coin.value = text
            if grew and moves(self._motion):  # a little pop, then back (Full only)
                self._coin.scale = COIN_POP
            self._page.update()

    def _coin_settled(self, _event: object = None) -> None:
        """Bring the coin back to its size once its pop has played."""
        if self._coin is not None and self._coin.scale != 1:
            self._coin.scale = 1
            self._coin.update()

    def _redraw(self) -> None:
        """Redraw the tab that's showing (something came in), and the counting tick with it."""
        if self._counting_item is not None:  # (a sync may have turned it off or on)
            self._counting_item.checked = self._companion.counting
        index = self._page.navigation_bar.selected_index if self._page.navigation_bar else 0
        self._tab(int(index))
