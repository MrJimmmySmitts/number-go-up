"""The Quest Board tab's pop-up forms: a quest, a step, and a stage's settings.

A quest has a title and what it's for; a step its words, whether it's a
checkpoint, and your notes on it; a stage a day to reach it by and a track.
"""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from numbergoup.domain.quest_board import (
    MAX_NOTES,
    MAX_QUEST_TITLE,
    MAX_STAGE,
    MAX_STEP_TITLE,
    MAX_SUMMARY,
    QuestState,
    Stage,
    Step,
)
from numbergoup.domain.quest_stages import MAX_TRACK
from numbergoup.ui_mobile.views.forms import DayButton, Form, field, name_chips
from numbergoup.ui_mobile.views.host import ScreenHost


def _limited(label: str, value: str, limit: int) -> ft.TextField:
    made = field(label, value)
    made.max_length = limit
    return made


class QuestForm:
    """Start a quest, or change or delete ``state``'s."""

    def __init__(
        self,
        host: ScreenHost,
        done: Callable[[], None],
        state: QuestState | None = None,
        *,
        opened: Callable[[int], None] | None = None,
    ) -> None:
        """Build the form; a new quest is passed to ``opened`` once started."""
        self.host = host
        self.state = state
        self.opened = opened
        quest = state.quest if state else None
        self.title = _limited("Quest", quest.title if quest else "", MAX_QUEST_TITLE)
        self.summary = _limited("What it's for", quest.summary if quest else "", MAX_SUMMARY)
        self.form = Form(
            host,
            "Change the quest" if state else "New quest",
            [self.title, self.summary],
            self.save,
            done=done,
            delete=self.delete if state else None,
            confirm="Its steps, and the XP they earned, go too.",
        )

    def show(self) -> None:
        """Pop it up."""
        self.form.show()

    def save(self) -> None:
        """Start the quest, or change it."""
        companion = self.host.companion
        title, summary = self.title.value or "", self.summary.value or ""
        if self.state is None:
            made = companion.new_quest(title, summary)
            if self.opened is not None:
                self.opened(made.quest.id)
        else:
            companion.change_quest(self.state.quest.id, title, summary)

    def delete(self) -> None:
        """Delete the quest and its steps."""
        assert self.state is not None
        gone = self.host.companion.delete_quest(self.state.quest.id)
        self.host.toast(f"Deleted the quest “{gone.quest.title}”.")


class StepForm:
    """Add a step to ``state``'s quest (in a stage), or change or delete ``step``."""

    def __init__(
        self,
        host: ScreenHost,
        state: QuestState,
        done: Callable[[], None],
        step: Step | None = None,
    ) -> None:
        """Build the form; a new step goes in the quest's last stage unless another is typed."""
        self.host = host
        self.state = state
        self.step = step
        stages = [stage.name for stage in state.stages if stage.name]
        self.stage = _limited("Stage (optional)", stages[-1] if stages else "", MAX_STAGE)
        self.title = _limited("Step", step.title if step else "", MAX_STEP_TITLE)
        self.details = ft.TextField(
            label="Details (optional)",
            value=step.details if step else "",
            dense=True,
            multiline=True,
            min_lines=2,
            capitalization=ft.TextCapitalization.SENTENCES,
        )
        self.gate = ft.Checkbox(
            label="A checkpoint: later stages wait until it's done",
            value=step.gate if step else False,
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
        fields: list[ft.Control] = [self.title, self.details, self.gate]
        if step is not None:
            fields.append(self.notes)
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
        gate = bool(self.gate.value)
        if self.step is None:
            companion.add_step(self.state.quest.id, title, details, self.stage.value or "", gate)
            return
        companion.change_step(self.step.id, title, details, gate)
        notes = self.notes.value or ""
        if notes != self.step.notes:
            companion.set_step_notes(self.step.id, notes)

    def delete(self) -> None:
        """Delete the step."""
        assert self.step is not None
        self.host.companion.delete_step(self.step.id)


class StageForm:
    """Set the day ``stage`` is to be reached by, and the track it's on."""

    def __init__(
        self, host: ScreenHost, state: QuestState, stage: Stage, done: Callable[[], None]
    ) -> None:
        """Build the form, filled in from ``stage``'s settings."""
        self.host = host
        self.state = state
        self.stage = stage
        self.day = DayButton(host, stage.due, optional=True)
        self.track = _limited("Track (optional), such as cart or it", stage.track, MAX_TRACK)
        self.form = Form(
            host,
            stage.name or "The stage",
            [ft.Text("Reach it by"), self.day.control, self.track],
            self.save,
            done=done,
        )

    def show(self) -> None:
        """Pop it up."""
        self.form.show()

    def save(self) -> None:
        """Save the stage's day and track."""
        self.host.companion.set_stage(
            self.state.quest.id, self.stage.name, self.day.day, self.track.value or ""
        )
