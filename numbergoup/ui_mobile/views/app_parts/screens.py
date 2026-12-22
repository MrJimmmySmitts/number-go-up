"""Which screen the phone app shows: login, linking, making or giving a profile, the tabs, a game.

:class:`Screens` is the part of the app that swaps what's on the page, with its
top and bottom bars: the profile screens have none, the open profile's five
tabs (:mod:`~numbergoup.ui_mobile.views.places`: Square, Write, Plan, Coffers and Play, each
a :class:`~numbergoup.ui_mobile.views.tab_group.TabGroup`) have both (the full version's
screens are view only until it's unlocked), and a game has a back arrow to Side Quests.
Leaving a game stops its clock. The top bar shows the coin there is to spend, as the
desktop's title bar does, and the sync button
(:class:`~numbergoup.ui_mobile.views.sync_mark.SyncMark`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flet as ft
from arcadeshell.flet.screen import GameScreen

from numbergoup.design import BODY_LARGE, SPACE_XS
from numbergoup.domain.constants import APP_NAME
from numbergoup.domain.usage import VISITS
from numbergoup.games.cabinets import Cabinet
from numbergoup.motion import MEDIUM_MS, SHORT_MS, duration, moves
from numbergoup.pictures import COIN
from numbergoup.remember import RememberedError
from numbergoup.shelf import built, phone_spec_for
from numbergoup.ui_mobile.views.app_parts.core import AppCore
from numbergoup.ui_mobile.views.budget_view import BudgetScreen
from numbergoup.ui_mobile.views.calendar_view import CalendarScreen
from numbergoup.ui_mobile.views.create_view import create_screen
from numbergoup.ui_mobile.views.game_view import game_screen, stop_game, take_locks_tour
from numbergoup.ui_mobile.views.give_view import give_screen
from numbergoup.ui_mobile.views.host import Tab
from numbergoup.ui_mobile.views.journal_view import JournalScreen
from numbergoup.ui_mobile.views.licence_view import licence_screen
from numbergoup.ui_mobile.views.link_view import link_screen
from numbergoup.ui_mobile.views.login_view import login_screen
from numbergoup.ui_mobile.views.notes_view import NotesScreen
from numbergoup.ui_mobile.views.pictures import COIN_SCALE, picture
from numbergoup.ui_mobile.views.places import (
    CALENDAR,
    COFFERS,
    GAMES,
    JOURNAL,
    NOTES,
    QUEST_BOARD,
    RECORDS,
    SQUARE,
    TABS,
    where,
)
from numbergoup.ui_mobile.views.quest_board_view import QuestBoardScreen
from numbergoup.ui_mobile.views.quests_view import TITLE as SIDE_QUESTS
from numbergoup.ui_mobile.views.quests_view import SideQuestsScreen
from numbergoup.ui_mobile.views.records_view import RecordsScreen
from numbergoup.ui_mobile.views.shed_view import shed_screen
from numbergoup.ui_mobile.views.square_view import TownSquareScreen
from numbergoup.ui_mobile.views.sync_mark import SyncMark
from numbergoup.ui_mobile.views.tab_group import TabGroup
from numbergoup.ui_mobile.views.theme_view import theme_screen
from numbergoup.wording.numbers import COUNTING_OFF, COUNTING_ON

COIN_TIP = "Coin: every finished task earns it"  # as on the desktop
COIN_POP = 1.25
"""How big the coin grows for a moment when it changes, at Full Animations."""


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
            stop_game(self._game)
            self._game = None
            if self._locks_tour is not None:  # (its cover is over every screen)
                self._locks_tour.close()
                self._locks_tour = None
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
        self._sync_mark = None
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

    def show_main(self, tab: int = 0, place: str = "") -> None:
        """Show the main screens for the open profile, on tab ``tab`` (at ``place``, if given)."""
        profile = self._companion.profile
        self._use_look()
        self._start_sounds()
        self._start_syncing()
        screens: dict[str, Tab] = {
            SQUARE: TownSquareScreen(self),
            JOURNAL: JournalScreen(self),
            NOTES: NotesScreen(self),
            CALENDAR: CalendarScreen(self),
            QUEST_BOARD: QuestBoardScreen(self),
            COFFERS: BudgetScreen(self),
            GAMES: SideQuestsScreen(self),
            RECORDS: RecordsScreen(self),
        }
        self._screens = [
            TabGroup(self, {place: screens[place] for place in spec.places}) for spec in TABS
        ]
        counting = ft.PopupMenuItem(COUNTING_ON, checked=self._companion.counting)
        counting.on_click = lambda _e: self._toggle_counting(counting)
        self._counting_item = counting
        self._sync_mark = SyncMark(self._page, self._palette, self._motion, self.sync)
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
                self._sync_mark.button,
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
                    icon=spec.icon,
                    selected_icon=spec.selected_icon,
                    label=spec.label,
                    tooltip=spec.tip,
                )
                for spec in TABS
            ],
            selected_index=tab,
            on_change=lambda event: self._tab(int(event.control.selected_index)),
        )
        if 0 <= tab < len(self._screens):
            self._screens[tab].choose(place)
        self._tab(tab)

    def _toggle_counting(self, item: ft.PopupMenuItem) -> None:
        """Count what's done in the app, or stop (Count clicks ... in the top bar's More)."""
        on = not self._companion.counting
        if self.attempt(lambda: self._companion.set_counting(on)):
            item.checked = on
            self.toast("Counting what you do in the app." if on else COUNTING_OFF)
            self._redraw()

    def show_game(self, cabinet: Cabinet, *, tour: bool = False) -> None:
        """Open ``cabinet``'s game full screen; the back arrow returns to Side Quests.

        ``tour``: Magical Locks' tour of its modes comes first, seen before or not.
        """
        if not built(cabinet):
            return
        self._page.navigation_bar = None
        self._sync_mark = None  # (off the page with the bars: a sync shows on coming back)
        self._page.appbar = ft.AppBar(
            leading=ft.IconButton(
                ft.Icons.ARROW_BACK,
                tooltip=SIDE_QUESTS,
                on_click=lambda _e: self.go(GAMES),
            ),
            title=ft.Text(SIDE_QUESTS),
        )
        spec = phone_spec_for(cabinet)
        screen = game_screen(self, spec) if spec is not None else shed_screen(self)
        self._show(ft.Container(screen.control, padding=12, expand=True))
        self._game = screen
        screen.start()
        if isinstance(screen, GameScreen):
            self._locks_tour = take_locks_tour(self, screen, asked=tour)

    def _tab(self, index: int) -> None:
        if not 0 <= index < len(self._screens):
            return
        group = self._screens[index]
        if self._page.navigation_bar is not None:
            self._page.navigation_bar.selected_index = index
        self._show(group.control)
        self.show_coin()
        group.refresh()

    def go(self, place: str) -> None:
        """Show the screen at ``place`` (:mod:`~numbergoup.ui_mobile.views.places`), in its tab."""
        tab, _index = where(place)
        if not self._screens or self._page.navigation_bar is None:  # (from a game: bars back)
            self.show_main(tab, place)
            return
        self._screens[tab].choose(place)
        self._tab(tab)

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
