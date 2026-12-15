"""The Quest Board tab: the quests, and one quest's steps to tick off.

The tab lists each quest as a card (steps done, a bar, what's next) with **Craft**
(a quest drafted by hand: a goal, its milestones and their steps) and the **Quest
Tome** (ready-made quests to add); tapping a card opens it in the tab: what it's
for, how far along, then each milestone's steps with a box to tick. Ticking says
what it earned. A locked step (a milestone step, a critical one, or one sealed by
a critical milestone) shows ``🔒`` and why under its words, and can't be ticked
yet. Tapping a step's words changes it, its notes and marks, or deletes it, and
tapping a milestone's heading sets its day, track and whether it's critical. The
pencil reshapes the quest in Craft. Web addresses in a step's details open in the
browser.
**All quests** goes back. Quest files and guides are imported on the computer
and reach the phone by syncing.
"""

from __future__ import annotations

import flet as ft

from numbergoup.design import CORNER_M, SPACE_M, SPACE_S, SPACE_XS, roles
from numbergoup.domain.errors import UserError
from numbergoup.domain.progress import Outcome
from numbergoup.domain.quest_board import Lock, QuestState, Stage, Step, lock
from numbergoup.ui_mobile.views.host import ScreenHost
from numbergoup.ui_mobile.views.moments import announce
from numbergoup.ui_mobile.views.quest_craft_view import CraftView
from numbergoup.ui_mobile.views.quest_forms import StageForm, StepForm
from numbergoup.ui_mobile.views.quest_tome_view import tome_controls
from numbergoup.ui_mobile.views.steady_rows import SteadyRows
from numbergoup.wording.quest_board import (
    CRAFT,
    MAIN_QUEST,
    NO_STEPS,
    linked,
    next_text,
    progress_text,
    share_text,
    stage_text,
    step_hints,
    step_title,
    told,
)

NO_QUESTS_HERE = (
    "No quests yet. Craft one, add one from the Quest Tome, or import a quest file on the "
    "computer: it comes over when you sync."
)
ALL_QUESTS = "All quests"


class QuestBoardScreen:
    """The Quest Board tab; :meth:`refresh` redraws it from the open profile."""

    def __init__(self, host: ScreenHost) -> None:
        """Build the (empty) screen, on the list of quests."""
        self.host = host
        self.open: int | None = None
        """The quest shown, or ``None`` for the list."""
        self.tome_open = False
        """Whether the Quest Tome is shown (in place of the list)."""
        self.craft: CraftView | None = None
        """Quest Craft, while it's shown (in place of everything else)."""
        self.list = ft.ListView(expand=True, spacing=SPACE_S, padding=16)
        self.rows = SteadyRows(self.list)  # (a tick sends only what changed)
        self._showing: tuple[int | None, bool, bool] | None = None
        self.control = self.list

    def refresh(self) -> None:
        """Redraw the quest that's open, or the list."""
        state = None
        if self.open is not None:
            try:
                state = self.host.companion.quest(self.open)
            except UserError:  # deleted, perhaps on the computer
                self.open = None
        showing = (self.open, self.tome_open, self.craft is not None)
        if showing != self._showing:  # another quest, or the list: start at the top
            self.list.controls = []
            self._showing = showing
        if self.craft is not None:
            self.rows.show(self.craft.controls())
        elif state is not None:
            self.rows.show(self._quest(state))
        elif self.tome_open:
            self.rows.show(
                tome_controls(self.host, lambda: self.show_tome(False), self.show_quest)
            )
        else:
            self.rows.show(self._board())
        self.host.page.update()

    def show_quest(self, quest_id: int | None) -> None:
        """Open the quest ``quest_id`` in the tab (``None`` for the list)."""
        self.open = quest_id
        self.tome_open = False
        self.craft = None
        self.refresh()

    def show_craft(self, state: QuestState | None = None) -> None:
        """Show Quest Craft in the tab, for a new quest or to reshape ``state``."""
        self.craft = CraftView(self.host, state, redraw=self.refresh, closed=self.show_quest)
        self.refresh()

    def show_tome(self, shown: bool = True) -> None:
        """Show the Quest Tome in the tab (or, with ``False``, the list again)."""
        self.open = None
        self.tome_open = shown
        self.craft = None
        self.refresh()

    # ----- the list -----

    def _board(self) -> list[ft.Control]:
        craft = ft.FilledButton(f"⚒ {CRAFT}", on_click=lambda _e: self.show_craft(), data="craft")
        tome = ft.OutlinedButton(
            "📜 Quest Tome", on_click=lambda _e: self.show_tome(), data="tome"
        )
        cards = [self._card(state) for state in self.host.companion.quests()]
        empty = [ft.Text(NO_QUESTS_HERE, color=self.host.colours.muted)]
        return [*(cards or empty), ft.Row([craft, tome], wrap=True)]

    def _card(self, state: QuestState) -> ft.Control:
        colours = self.host.colours
        colour = colours.green if state.finished else roles(colours).accent_text
        return ft.Container(
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Text(
                                state.quest.title, weight=ft.FontWeight.W_600, size=16, expand=True
                            ),
                            ft.Text(share_text(state), color=colour, weight=ft.FontWeight.W_700),
                        ]
                    ),
                    self._bar(state, colour),
                    ft.Text(next_text(state), size=12, color=colours.muted, max_lines=2),
                ],
                spacing=8,
            ),
            padding=SPACE_M,
            border_radius=CORNER_M,
            bgcolor=colours.surface,
            border=ft.Border.all(1, colours.green if state.finished else colours.border),
            on_click=lambda _e, quest_id=state.quest.id: self.show_quest(quest_id),
            data=state.quest.id,
        )

    def _bar(self, state: QuestState, colour: str) -> ft.Control:
        return ft.ProgressBar(
            value=state.fraction,
            color=colour,
            bgcolor=self.host.colours.track,
            bar_height=8,
            border_radius=4,
        )

    # ----- one quest -----

    def _quest(self, state: QuestState) -> list[ft.Control]:
        colours = self.host.colours
        colour = colours.green if state.finished else roles(colours).accent_text
        main = self.host.companion.main_quest()
        is_main = main is not None and main.quest.id == state.quest.id
        top = ft.Row(
            [
                ft.TextButton(f"‹ {ALL_QUESTS}", on_click=lambda _e: self.show_quest(None)),
                ft.Container(expand=True),
                ft.IconButton(
                    ft.Icons.STAR if is_main else ft.Icons.STAR_BORDER,
                    tooltip=f"Stop it being the {MAIN_QUEST}"
                    if is_main
                    else f"Make it the {MAIN_QUEST}: its next step goes on the Town Square",
                    on_click=lambda _e: self.toggle_main(state, is_main),
                    visible=not state.finished,
                    data="main",
                ),
                ft.IconButton(
                    ft.Icons.EDIT,
                    tooltip="Reshape the quest in Craft, or delete it",
                    on_click=lambda _e: self.show_craft(state),
                    data="recraft",
                ),
            ]
        )
        head: list[ft.Control] = [
            top,
            ft.Text(state.quest.title, size=22, weight=ft.FontWeight.W_700),
        ]
        if state.quest.summary:
            head.append(ft.Text(state.quest.summary, color=colours.muted))
        head += [
            ft.Text(progress_text(state), color=colour, weight=ft.FontWeight.W_600),
            self._bar(state, colour),
        ]
        steps: list[ft.Control] = []
        for stage in state.stages:
            if stage.name or len(state.stages) > 1:
                steps.append(self._heading(state, stage))
            steps += [self._step(state, step, lock(state, step.id)) for step in stage.steps]
        add = ft.FilledButton(
            "+ Step",
            icon=ft.Icons.ADD,
            on_click=lambda _e: StepForm(self.host, state, self.refresh).show(),
        )
        return [*head, *(steps or [ft.Text(NO_STEPS, color=colours.muted)]), add]

    def _heading(self, state: QuestState, stage: Stage) -> ft.Control:
        return ft.Container(
            ft.Text(
                stage_text(stage).upper(),
                size=11,
                color=self.host.colours.muted,
                weight=ft.FontWeight.W_700,
            ),
            on_click=lambda _e: StageForm(self.host, state, stage, self.refresh).show(),
            tooltip="Tap to set the milestone's day, its track, and if it's critical",
        )

    def _details(self, text: str) -> ft.Control:
        colours = self.host.colours
        pieces = linked(text)
        if all(address is None for _piece, address in pieces):
            return ft.Text(text, size=12, color=colours.muted)
        spans = [
            ft.TextSpan(piece)
            if address is None
            else ft.TextSpan(
                piece,
                url=address,
                style=ft.TextStyle(
                    color=roles(colours).accent_text, decoration=ft.TextDecoration.UNDERLINE
                ),
            )
            for piece, address in pieces
        ]
        return ft.Text(spans=spans, size=12, color=colours.muted)

    def _step(self, state: QuestState, step: Step, locked: Lock | None = None) -> ft.Control:
        colours = self.host.colours
        done = step.done is not None
        words: list[ft.Control] = []
        words.append(
            ft.Text(
                step_title(step, locked),
                color=colours.muted if done else colours.text,
                style=ft.TextStyle(decoration=ft.TextDecoration.LINE_THROUGH) if done else None,
            )
        )
        if step.details:
            words.append(self._details(step.details))
        if step.notes:
            words.append(ft.Text(f"✎ {step.notes}", size=12, color=colours.muted, italic=True))
        if locked is not None:
            words.append(ft.Text(locked.text, size=12, color=colours.muted, data="lock"))
        return ft.Container(
            content=ft.Row(
                [
                    ft.Checkbox(
                        value=done,
                        disabled=locked is not None,
                        tooltip="\n".join(step_hints(step, locked)) or None,
                        on_change=lambda e, s=step: self.toggle(s, bool(e.control.value)),
                        data=step.id,
                    ),
                    ft.Container(
                        ft.Column(words, spacing=SPACE_XS, tight=True),
                        expand=True,
                        on_click=lambda _e, s=step: StepForm(
                            self.host, state, self.refresh, s
                        ).show(),
                    ),
                ],
                vertical_alignment=ft.CrossAxisAlignment.START,
            ),
            padding=ft.Padding.symmetric(horizontal=SPACE_S, vertical=4),
            border_radius=CORNER_M,
            bgcolor=colours.surface,
        )

    def toggle_main(self, state: QuestState, is_main: bool) -> None:
        """Make ``state`` the Main Quest, or stop it being one."""
        quest_id = None if is_main else state.quest.id
        if self.host.attempt(lambda: self.host.companion.set_main_quest(quest_id)):
            self.host.toast(
                f"No longer the {MAIN_QUEST}."
                if is_main
                else f"The {MAIN_QUEST}: its next step is on the Town Square."
            )
        self.refresh()

    def toggle(self, step: Step, done: bool) -> None:
        """Tick ``step`` off (saying what it earned), or put it back to do."""
        companion = self.host.companion
        if done:
            earned: list[Outcome] = []

            def tick() -> None:
                earned.append(companion.tick_step(step.id))

            if self.host.attempt(tick):
                announce(self.host, earned[0], told(step.title, earned[0]))
        else:
            self.host.attempt(lambda: companion.untick_step(step.id))
        self.refresh()
