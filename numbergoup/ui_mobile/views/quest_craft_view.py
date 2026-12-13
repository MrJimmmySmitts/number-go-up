"""Quest Craft on the phone's Quest Board tab: the goal, its milestones and their steps.

It shows in the tab, as the Quest Tome does, for a new quest or to reshape one
(see :mod:`numbergoup.domain.quest_craft`). The draft is kept here while it's
open: typing changes it in place, so only adding or removing a milestone or step
draws the screen again. **Craft it** (or **Save**) says what's missing, if
anything; saving a reshaped quest that removes ticked steps asks first, and so
does deleting the quest.
"""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from numbergoup.design import CORNER_M, SPACE_M, SPACE_XS
from numbergoup.domain.quest_board import (
    MAX_QUEST_TITLE,
    MAX_STAGE,
    MAX_STEP_TITLE,
    MAX_SUMMARY,
    QuestState,
)
from numbergoup.domain.quest_craft import (
    Draft,
    DraftMilestone,
    DraftStep,
    draft_of,
    losing,
    new_draft,
)
from numbergoup.ui_mobile.views.forms import DayButton
from numbergoup.ui_mobile.views.host import ScreenHost
from numbergoup.wording.quest_board import CRAFT, CRAFT_HINT, NEW_STAGE, RECRAFT_HINT


def _field(label: str, value: str, limit: int, typed: Callable[[str], None]) -> ft.TextField:
    made = ft.TextField(
        label=label,
        value=value,
        dense=True,
        max_length=limit,
        capitalization=ft.TextCapitalization.SENTENCES,
    )
    made.on_change = lambda e: typed(e.control.value or "")
    return made


class CraftView:
    """Quest Craft, for a new quest or ``state``'s; :meth:`controls` draws it."""

    def __init__(
        self,
        host: ScreenHost,
        state: QuestState | None,
        *,
        redraw: Callable[[], None],
        closed: Callable[[int | None], None],
    ) -> None:
        """Start from a fresh draft or ``state``'s; ``closed`` gets the quest to open after.

        ``redraw`` draws the tab again (after a milestone or step comes or goes).
        """
        self.host = host
        self.state = state
        self.redraw = redraw
        self.closed = closed
        self.draft: Draft = new_draft() if state is None else draft_of(state)
        self.asking: str | None = None
        """What's waiting on a second tap: ``"save"`` or ``"delete"``."""

    # ----- drawing -----

    def controls(self) -> list[ft.Control]:
        """Return the screen: the way back, the goal, each milestone, and the buttons."""
        draft = self.draft
        back = self.state.quest.id if self.state else None
        shown: list[ft.Control] = [
            ft.TextButton("‹ Back", on_click=lambda _e: self.closed(back)),
            ft.Text(f"⚒ {CRAFT}", size=22, weight=ft.FontWeight.W_700),
            ft.Text(
                CRAFT_HINT if self.state is None else RECRAFT_HINT, color=self.host.colours.muted
            ),
            _field("The goal", draft.goal, MAX_QUEST_TITLE, lambda v: setattr(draft, "goal", v)),
            _field(
                "What it's for (optional)",
                draft.summary,
                MAX_SUMMARY,
                lambda v: setattr(draft, "summary", v),
            ),
        ]
        if draft.loose:
            shown.append(self._card(DraftMilestone(NEW_STAGE, draft.loose), loose=True))
        shown += [self._card(milestone) for milestone in draft.milestones]
        shown.append(
            ft.OutlinedButton(
                "+ Milestone", icon=ft.Icons.ADD, on_click=lambda _e: self.add_milestone()
            )
        )
        shown += self._buttons()
        return shown

    def _card(self, milestone: DraftMilestone, *, loose: bool = False) -> ft.Control:
        colours = self.host.colours
        words: list[ft.Control] = []
        if loose:
            words.append(ft.Text(NEW_STAGE.upper(), size=11, weight=ft.FontWeight.W_700))
        else:
            day = DayButton(
                self.host,
                milestone.due,
                optional=True,
                changed=lambda picked: setattr(milestone, "due", picked),
            )
            words += [
                ft.Row(
                    [
                        ft.Container(
                            _field(
                                "Milestone",
                                milestone.name,
                                MAX_STAGE,
                                lambda v: setattr(milestone, "name", v),
                            ),
                            expand=True,
                        ),
                        ft.IconButton(
                            ft.Icons.DELETE_OUTLINE,
                            tooltip="Remove the milestone and its steps",
                            on_click=lambda _e: self.remove_milestone(milestone),
                        ),
                    ]
                ),
                day.control,
            ]
        words += [self._step(milestone, step) for step in milestone.steps]
        if not loose:
            words.append(ft.TextButton("+ Step", on_click=lambda _e: self.add_step(milestone)))
        return ft.Container(
            content=ft.Column(words, spacing=SPACE_XS, tight=True),
            padding=SPACE_M,
            border_radius=CORNER_M,
            bgcolor=colours.surface,
            border=ft.Border.all(1, colours.border),
        )

    def _step(self, milestone: DraftMilestone, step: DraftStep) -> ft.Control:
        field = _field(
            "✓ Step (done)" if step.done else "Step",
            step.title,
            MAX_STEP_TITLE,
            lambda v: setattr(step, "title", v),
        )
        return ft.Row(
            [
                ft.Container(field, expand=True),
                ft.IconButton(
                    ft.Icons.CLOSE,
                    tooltip="Remove the step" + (": its XP goes too" if step.done else ""),
                    on_click=lambda _e: self.remove_step(milestone, step),
                ),
            ]
        )

    def _buttons(self) -> list[ft.Control]:
        colours = self.host.colours
        if self.asking == "save" and self.state is not None:
            ticked = len(losing(self.state, self.draft))
            question = f"That removes {ticked} ticked step(s), and their XP. Save anyway?"
        elif self.asking == "delete" and self.state is not None:
            question = f"Delete “{self.state.quest.title}”? Its steps and their XP go too."
        else:
            question = ""
        save = ft.FilledButton(
            "⚒ Craft it" if self.state is None else "Save",
            on_click=lambda _e: self.save(),
            data="craft",
        )
        row: list[ft.Control] = [save]
        if self.state is not None:
            row.append(
                ft.TextButton(
                    "Delete the quest",
                    style=ft.ButtonStyle(color=colours.red),
                    on_click=lambda _e: self.delete(),
                    data="delete-quest",
                )
            )
        shown: list[ft.Control] = [ft.Row(row, wrap=True)]
        if question:
            shown.insert(0, ft.Text(question, color=colours.red))
        return shown

    # ----- changing the draft -----

    def add_milestone(self) -> None:
        """Add a milestone at the end, with a line for its first step."""
        self.draft.milestones.append(DraftMilestone(steps=[DraftStep()]))
        self._changed()

    def remove_milestone(self, milestone: DraftMilestone) -> None:
        """Take ``milestone``, and its steps, out of the draft."""
        self.draft.milestones.remove(milestone)
        self._changed()

    def add_step(self, milestone: DraftMilestone) -> None:
        """Add a line for a step at the end of ``milestone``."""
        milestone.steps.append(DraftStep())
        self._changed()

    def remove_step(self, milestone: DraftMilestone, step: DraftStep) -> None:
        """Take ``step`` out of ``milestone`` (the steps in none share the draft's list)."""
        milestone.steps.remove(step)
        self._changed()

    def _changed(self) -> None:
        self.asking = None
        self.redraw()

    # ----- saving -----

    def save(self) -> None:
        """Craft or reshape the quest (asking first if ticked steps go), then open it."""
        companion = self.host.companion
        state = self.state
        if state is not None and losing(state, self.draft) and self.asking != "save":
            self.asking = "save"
            self.redraw()
            return
        made: list[QuestState] = []
        if state is None:
            worked = self.host.attempt(lambda: made.append(companion.craft_quest(self.draft)))
        else:
            worked = self.host.attempt(
                lambda: made.append(companion.recraft_quest(state.quest.id, self.draft))
            )
        if not worked:
            self.asking = None
            return
        verb = "Crafted" if state is None else "Reshaped"
        self.host.toast(f"{verb} “{made[0].quest.title}”: {made[0].total} steps.")
        self.closed(made[0].quest.id)

    def delete(self) -> None:
        """Delete the quest, once asked twice, and go back to the list."""
        state = self.state
        if state is None:
            return
        if self.asking != "delete":
            self.asking = "delete"
            self.redraw()
            return
        if self.host.attempt(lambda: self.host.companion.delete_quest(state.quest.id)):
            self.host.toast(f"Deleted the quest “{state.quest.title}”.")
            self.closed(None)
