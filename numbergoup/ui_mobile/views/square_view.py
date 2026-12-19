"""The Town Square tab, the phone's home: the character, the board, the journal, the widgets.

Top to bottom: the Character card (:mod:`~numbergoup.ui_mobile.views.character_card`),
the Bounty Board, today's Journal, then At a glance: the widgets
(:mod:`~numbergoup.ui_mobile.views.glance_view`) show Coming up, the latest note and the
Coffers, each tapping through to its own screen. Each section folds to its title with a
tap on it, and stays folded on this phone (:mod:`~numbergoup.ui_mobile.views.fold_view`).

The board stacks the desktop's columns: a Dailies / Weeklies / Monthlies /
Yearlies switch over the
list, with boxes to add a task and to find one in the list (it shows the phone's limit of
tasks, then Show all; a search shows every task found, and adding one shows them all, so
it's seen arriving); then the Main
Quest's stage (with a switch to the challenges) or, with no Main Quest, the
challenges. The phone remembers its own list and side. Tasks that can be done now are
held to complete; a duty due another day (weekly, monthly or yearly) is shown
with its badge, as on the desktop. Done today stays at the foot, with Undo.
"""

from __future__ import annotations

import flet as ft
from sketchkit.palette import Palette

from numbergoup.design import CORNER_M, SPACE_M, SPACE_S, TITLE_SMALL, roles
from numbergoup.domain.outline import bullet_line
from numbergoup.domain.progress import Outcome
from numbergoup.domain.quest_board import QuestState
from numbergoup.palette import rarity_colour
from numbergoup.pocket.board import (
    CHALLENGES,
    DAILY,
    LIST_NAMES,
    SIDE_NAMES,
    WeekDuty,
)
from numbergoup.pocket.square import ALL, JOURNAL, WIDGETS, within
from numbergoup.pocket.square import BOARD as BOARD_SECTION
from numbergoup.pocket.square import CHARACTER as CHARACTER_SECTION
from numbergoup.pocket.today import Today, TodayTask
from numbergoup.pocket.words import (
    ADD_JOURNAL,
    ADD_TASK,
    ALL_DONE_DAILY,
    FIND_TASK,
    NO_CHALLENGES,
    NOTHING_FOUND,
    empty_list,
    gain_lines,
    outcome_text,
)
from numbergoup.ui_mobile.views.board_view import (
    badge,
    badge_colour,
    choice_switch,
    new_set_button,
    waiting_row,
)
from numbergoup.ui_mobile.views.character_card import character_card
from numbergoup.ui_mobile.views.fold_view import fold_banner, fold_row, show_more
from numbergoup.ui_mobile.views.glance_view import glance_widgets
from numbergoup.ui_mobile.views.hold import hold_row
from numbergoup.ui_mobile.views.host import ScreenHost
from numbergoup.ui_mobile.views.main_quest_card import main_quest_card
from numbergoup.ui_mobile.views.moments import announce
from numbergoup.ui_mobile.views.notes_view import PHONE_INDENT
from numbergoup.ui_mobile.views.row_motion import Fresh
from numbergoup.ui_mobile.views.steady_rows import SteadyRows
from numbergoup.ui_mobile.views.suggestions_view import suggestion_controls
from numbergoup.wording.late import DO_LATE, NOT_NOW, late_question

TITLE = "Town Square"
BOARD = "Bounty Board"
GLANCE = "At a glance"


class TownSquareScreen:
    """The Town Square tab; :meth:`refresh` redraws it from the open profile."""

    def __init__(self, host: ScreenHost) -> None:
        """Build the (empty) screen; call :meth:`refresh` to fill it."""
        self.host = host
        self.list = ft.ListView(expand=True, spacing=SPACE_S, padding=16)
        self.rows = SteadyRows(self.list)  # (a redraw sends only what changed)
        self.journal_field = ft.TextField(
            hint_text=ADD_JOURNAL, dense=True,
            capitalization=ft.TextCapitalization.SENTENCES, on_submit=self._add_journal,
        )  # fmt: skip
        self.add_field = ft.TextField(
            hint_text=ADD_TASK, dense=True, prefix_icon=ft.Icons.ADD,
            capitalization=ft.TextCapitalization.SENTENCES, on_submit=self._quick_add,
        )  # fmt: skip
        self.find_field = ft.TextField(
            hint_text=FIND_TASK, dense=True, prefix_icon=ft.Icons.SEARCH,
            on_change=lambda _event: self.refresh(),
        )  # fmt: skip
        self.fresh = Fresh(host)  # (rows just added or brought back arrive lit)
        self.spot: tuple[float, float] | None = None  # (where a task was last pressed)
        self.expanded = False  # (whether the list shows every task, past the limit)
        self.folded: frozenset[str] = frozenset()
        self.limit = ALL  # (how many tasks the list shows before Show all; read on refresh)
        self.control = self.list

    def refresh(self) -> None:
        """Redraw everything from the open profile."""
        companion = self.host.companion
        today = companion.today()
        self.folded = companion.folded()
        self.limit = companion.board_limit()
        controls: list[ft.Control] = [
            character_card(
                today,
                self.host.colours,
                folded=CHARACTER_SECTION in self.folded,
                on_fold=lambda: self._fold(CHARACTER_SECTION),
            ),
            *self._board(today),
            self._journal(today),
            *self._widgets(),
        ]
        self.rows.show(controls)
        self.host.page.update()

    def _banner(self, text: str, section: str) -> ft.Control:
        """Return ``section``'s banner, which folds it."""
        folded = section in self.folded
        return fold_banner(text, folded, lambda: self._fold(section), self.host.colours, section)

    def _widgets(self) -> list[ft.Control]:
        """Return At a glance and its widgets (none at all if there's nothing to show)."""
        widgets = glance_widgets(self.host, self.host.companion.glance(), self.refresh, self.fresh)
        if not widgets:
            return []
        banner = self._banner(GLANCE, WIDGETS)
        return [banner] if WIDGETS in self.folded else [banner, *widgets]

    # ----- the board -----

    def _board(self, today: Today) -> list[ft.Control]:
        """Return the Bounty Board: its list, the Main Quest or challenges, and Done today."""
        banner = self._banner(BOARD, BOARD_SECTION)
        if BOARD_SECTION in self.folded:
            return [banner]
        listed = self.host.companion.board_list()
        controls: list[ft.Control] = [
            banner,
            choice_switch(LIST_NAMES, listed, self._choose_list, "list"),
            self.add_field,
            self.find_field,
        ]
        controls += self._daily(today) if listed == DAILY else self._duties(listed)
        controls += self._quest_or_challenges()
        if today.done:
            controls.append(_heading("Done today", self.host.colours))
            controls += [self._done_row(item) for item in today.done]
        return controls

    def _searching(self) -> bool:
        return bool((self.find_field.value or "").strip())

    def _limit(self) -> int | None:
        """Return how many tasks the list shows, or ``None`` for every one."""
        unlimited = self.expanded or self._searching() or self.limit == ALL
        return None if unlimited else self.limit

    def _more(self, total: int) -> list[ft.Control]:
        """Return Show all (or Show fewer) under a list of ``total`` tasks, if it's cut short."""
        if self.limit == ALL or total <= self.limit or self._searching():
            return []
        return [show_more(total - self.limit, self.expanded, self._show_all)]

    def _show_all(self) -> None:
        self.expanded = not self.expanded
        self.refresh()

    def _quest_or_challenges(self) -> list[ft.Control]:
        """Return the Main Quest's card (with the switch), or the challenges."""
        companion = self.host.companion
        state: QuestState | None = companion.main_quest()
        if state is None:
            return self._challenges()
        side = companion.board_side()
        switch = choice_switch(SIDE_NAMES, side, self._choose_side, "side")
        if side == CHALLENGES:
            return [switch, *self._challenges()]
        return [switch, main_quest_card(self.host, state, self.refresh)]

    def _found(self, item: TodayTask) -> bool:
        """Return whether ``item``'s title has every word typed in the find box."""
        title = item.title.casefold()
        return all(word in title for word in (self.find_field.value or "").casefold().split())

    def _daily(self, today: Today) -> list[ft.Control]:
        if not today.duties and not today.daily:
            more = suggestion_controls(self.host, self.refresh) if today.done else []
            return [self._note(ALL_DONE_DAILY), *more]
        found = {
            heading: [item for item in items if self._found(item)]
            for heading, items in (("Duties today", today.duties), ("Daily", today.daily))
        }
        total = sum(len(items) for items in found.values())
        room = total if (limit := self._limit()) is None else limit
        controls: list[ft.Control] = []
        for heading, items in found.items():
            shown = within(items, room)[0] if room else []
            room -= len(shown)
            if shown:
                controls.append(_heading(heading, self.host.colours))
                controls += [self._held(item) for item in shown]
        return [*controls, *self._more(total)] if controls else [self._note(NOTHING_FOUND)]

    def _duties(self, listed: str) -> list[ft.Control]:
        """Return the Weeklies, Monthlies or Yearlies (``listed``)."""
        duties, any_at_all = self.host.companion.board().duties(listed)
        if not duties:
            return [self._note(empty_list(listed, any_at_all))]
        found = [duty for duty in duties if self._found(duty.task)]
        limit = self._limit()
        shown = found if limit is None else within(found, limit)[0]
        rows = [self._duty(duty) for duty in shown]
        return [*rows, *self._more(len(found))] if rows else [self._note(NOTHING_FOUND)]

    def _challenges(self) -> list[ft.Control]:
        board = self.host.companion.board()
        rows = [self._held(item) for item in board.challenges]
        return [*(rows or [self._note(NO_CHALLENGES)]), new_set_button(self._new_set)]

    def _duty(self, duty: WeekDuty) -> ft.Control:
        colours = self.host.colours
        if duty.due:
            return waiting_row(duty, colours, self._not_yet)
        return ft.Column(
            [badge(duty.badge, badge_colour(duty, colours)), self._held(duty.task, duty.late)],
            spacing=4,
        )

    def _held(self, item: TodayTask, late: str = "") -> ft.Control:
        """Return ``item`` to hold; a ``late`` one (a missed duty) asks before it's done."""
        return self.fresh.row(
            ("task", item.task_id),
            hold_row(
                self.host.page,
                item,
                self.host.colours,
                (lambda held: self._ask_late(held, late)) if late else self._complete,
                self._too_soon,
                on_press=self._charge,
                on_let_go=self.host.sounds.stop,
                on_spot=self._pressed_at,
                motion=self.host.motion,
            ),
        )

    def _note(self, text: str) -> ft.Control:
        return ft.Text(text, color=self.host.colours.muted)

    # ----- parts -----

    def _journal(self, today: Today) -> ft.Control:
        colours = self.host.colours
        tier = today.journal_tier
        heading = f"Journal  ·  {tier.label}" if tier else "Journal"
        colour = rarity_colour(tier, colours) if tier else colours.muted
        title = ft.Text(heading, weight=ft.FontWeight.W_600, color=colour)
        folded = JOURNAL in self.folded
        lines: list[ft.Control] = [
            fold_row(title, folded, lambda: self._fold(JOURNAL), colours, JOURNAL)
        ]
        if not folded:
            lines += [
                ft.Text(bullet_line(level, text, PHONE_INDENT), size=14)
                for level, text in today.journal
            ]
            lines.append(self.journal_field)
        return ft.Container(
            content=ft.Column(lines, spacing=SPACE_S),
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

    def _pressed_at(self, x: float, y: float) -> None:
        self.spot = (x, y)

    def _charge(self, item: TodayTask) -> None:
        self.host.sounds.play(f"charge_{item.rarity.value}")

    def _ask_late(self, item: TodayTask, late: str) -> None:
        """Ask whether to do ``item`` late (it ``late``); do it if so."""
        heading, question = late_question(item.title, late)
        page = self.host.page

        def answered(do_it: bool) -> None:
            page.pop_dialog()
            if do_it:
                self._complete(item)
            else:
                self.host.sounds.stop()
                self.refresh()

        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text(heading),
                content=ft.Text(question),
                actions=[
                    ft.TextButton(NOT_NOW, on_click=lambda _e: answered(False)),
                    ft.FilledButton(DO_LATE, on_click=lambda _e: answered(True)),
                ],
            )
        )

    def _complete(self, item: TodayTask) -> None:
        outcome: list[Outcome] = []
        if self.host.attempt(lambda: outcome.append(self.host.companion.complete(item.task_id))):
            announce(
                self.host,
                outcome[0],
                outcome_text(item, outcome[0]),
                rising=gain_lines(outcome[0]),
                at=self.spot,
            )
            self.host.show_coin()
        else:
            self.host.sounds.stop()
        self.refresh()

    def _fold(self, section: str) -> None:
        if self.host.attempt(lambda: self.host.companion.fold(section)):
            self.refresh()

    def _choose_list(self, key: str) -> None:
        self.host.companion.set_board_list(key)
        self.expanded = False
        self.refresh()

    def _choose_side(self, side: str) -> None:
        self.host.companion.set_board_side(side)
        self.refresh()

    def _new_set(self) -> None:
        if self.host.attempt(self.host.companion.new_challenges):
            self.host.sounds.play("dice")
            board = self.host.companion.board()
            self.fresh.mark_all(("task", item.task_id) for item in board.challenges)
        self.refresh()

    def _not_yet(self, duty: WeekDuty) -> None:
        self.host.toast(f"{duty.task.title} {duty.due}.")

    def _too_soon(self) -> None:
        self.host.toast("Keep holding until the ring fills.")

    def _undo(self, item: TodayTask) -> None:
        if self.host.attempt(lambda: self.host.companion.undo(item.task_id)):
            self.host.sounds.undo()
            self.fresh.mark(("task", item.task_id))  # (back on the board, lit)
            self.host.show_coin()
        self.refresh()

    def _quick_add(self, _event: object = None) -> None:
        text = self.add_field.value
        added: list[int] = []
        if self.host.attempt(lambda: added.append(self.host.companion.quick_add(text))):
            self.add_field.value = ""
            self.fresh.mark(("task", added[0]))  # (it arrives lit on the board)
            self.expanded = True  # (it goes at the end, so the whole list shows)
            self.refresh()

    def _add_journal(self, _event: object = None) -> None:
        text = self.journal_field.value
        earned: list[Outcome | None] = []
        if self.host.attempt(lambda: earned.append(self.host.companion.add_journal(text))):
            self.journal_field.value = ""
            if earned[0] is not None:
                announce(self.host, earned[0], "Written in the journal.")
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
