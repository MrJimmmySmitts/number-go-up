"""The Quest Board tab's pop-up forms: a step, and a milestone's settings.

A step has its words, your notes on it, and its marks (its milestone's step, or
critical); a milestone a day to reach it by, a track, and whether it's critical. A
quest itself is made and reshaped in Quest Craft
(:mod:`numbergoup.ui_mobile.views.quest_craft_view`).
"""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from numbergoup.domain.quest_board import (
    MAX_NOTES,
    MAX_STAGE,
    MAX_STEP_TITLE,
    QuestState,
    Stage,
    Step,
)
from numbergoup.domain.quest_stages import MAX_TRACK
from numbergoup.ui_mobile.views.forms import DayButton, Form, field, name_chips
from numbergoup.ui_mobile.views.host import ScreenHost
from numbergoup.wording.quest_board import (
    CRITICAL_STAGE_HINT,
    CRITICAL_STEP,
    CRITICAL_STEP_HINT,
    MILESTONE_STEP,
    MILESTONE_STEP_HINT,
)


def _mark(label: str, hint: str, value: bool) -> ft.Checkbox:
    return ft.Checkbox(label=label, value=value, tooltip=hint)


def _limited(label: str, value: str, limit: int) -> ft.TextField:
    made = field(label, value)
    made.max_length = limit
    return made


class StepForm:
    """Add a step to ``state``'s quest (in a milestone), or change or delete ``step``."""

    def __init__(
        self,
        host: ScreenHost,
        state: QuestState,
        done: Callable[[], None],
        step: Step | None = None,
    ) -> None:
        """Build the form; a new step goes in the last milestone unless another is typed."""
        self.host = host
        self.state = state
        self.step = step
        stages = [stage.name for stage in state.stages if stage.name]
        self.stage = _limited("Milestone (optional)", stages[-1] if stages else "", MAX_STAGE)
        self.title = _limited("Step", step.title if step else "", MAX_STEP_TITLE)
        self.details = ft.TextField(
            label="Details (optional)",
            value=step.details if step else "",
            dense=True,
            multiline=True,
            min_lines=2,
            capitalization=ft.TextCapitalization.SENTENCES,
        )
        self.notes = ft.TextField(
            label="Your notes",
            value=step.notes if step else "",
            dense=True,
            multiline=True,
            min_lines=2,
            max_length=MAX_NOTES,
            capitalization=ft.TextCapitalization.SENTENCES,
        )
        self.milestone = _mark(MILESTONE_STEP, MILESTONE_STEP_HINT, bool(step and step.milestone))
        self.critical = _mark(CRITICAL_STEP, CRITICAL_STEP_HINT, bool(step and step.critical))
        fields: list[ft.Control] = [self.title, self.details]
        if step is not None:
            fields += [self.notes, self.milestone, self.critical]
        if step is None:
            fields = [self.stage, name_chips(stages, self.stage, host.page), *fields]
        self.form = Form(
            host,
            "Change the step" if step else "New step",
            fields,
            self.save,
            done=done,
            delete=self.delete if step else None,
        )

    def show(self) -> None:
        """Pop it up."""
        self.form.show()

    def save(self) -> None:
        """Add the step, or change it."""
        companion = self.host.companion
        title, details = self.title.value or "", self.details.value or ""
        if self.step is None:
            companion.add_step(self.state.quest.id, title, details, self.stage.value or "")
            return
        companion.change_step(self.step.id, title, details)
        notes = self.notes.value or ""
        if notes != self.step.notes:
            companion.set_step_notes(self.step.id, notes)
        milestone, critical = bool(self.milestone.value), bool(self.critical.value)
        if (milestone, critical) != (self.step.milestone, self.step.critical):
            companion.set_step_marks(self.step.id, milestone=milestone, critical=critical)

    def delete(self) -> None:
        """Delete the step."""
        assert self.step is not None
        self.host.companion.delete_step(self.step.id)


class StageForm:
    """Set the day the milestone ``stage`` is to be reached by, its track, and if it's critical."""

    def __init__(
        self, host: ScreenHost, state: QuestState, stage: Stage, done: Callable[[], None]
    ) -> None:
        """Build the form, filled in from ``stage``'s settings."""
        self.host = host
        self.state = state
        self.stage = stage
        self.day = DayButton(host, stage.due, optional=True)
        self.track = _limited("Track (optional), such as cart or it", stage.track, MAX_TRACK)
        self.critical = _mark("Critical", CRITICAL_STAGE_HINT, stage.critical)
        self.critical.visible = bool(stage.name)
        self.form = Form(
            host,
            stage.name or "The milestone",
            [ft.Text("Reach it by"), self.day.control, self.track, self.critical],
            self.save,
            done=done,
        )

    def show(self) -> None:
        """Pop it up."""
        self.form.show()

    def save(self) -> None:
        """Save the milestone's day, track and whether it's critical."""
        self.host.companion.set_stage(
            self.state.quest.id,
            self.stage.name,
            self.day.day,
            self.track.value or "",
            critical=bool(self.critical.value),
        )
