"""Quest Craft: a quest drafted by hand, an overall goal, its milestones and their steps.

A :class:`Draft` is what the Craft window holds while it's open: the goal (the
quest's title), what it's for, and its milestones, each a name, a day to reach it
by and its steps. Milestones and steps are added and removed freely; nothing is
kept until it's crafted. A draft can be made from a quest already on the board
(:func:`draft_of`), to reshape it: its steps keep their ids, so what's ticked, its
details and notes stay with them.

:func:`checked` tidies a draft and refuses one that can't be a quest, saying why;
blank steps are left out, as the window keeps an empty line ready to type in.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from numbergoup.domain.errors import UserError
from numbergoup.domain.quest_board import (
    MAX_STEPS,
    QuestState,
    Step,
    clean_quest_title,
    clean_stage,
    clean_step_title,
    clean_summary,
)
from numbergoup.domain.quest_file import QuestPlan, StagePlan, StepPlan
from numbergoup.domain.quest_stages import StageSetting


@dataclass
class DraftStep:
    """A step in a draft: its words, and its id if it's one of the quest's already."""

    title: str = ""
    id: int | None = None
    done: bool = False
    """Whether it's ticked (shown, not changed, in the Craft window)."""


@dataclass
class DraftMilestone:
    """A milestone in a draft: its name, steps, day to reach it by, and track."""

    name: str = ""
    steps: list[DraftStep] = field(default_factory=list)
    due: date | None = None
    track: str = ""
    """Kept as it was: a track is set on the quest's page."""
    critical: bool = False
    """Kept as it was: whether it's critical is set on the quest's page."""


@dataclass
class Draft:
    """A quest as drafted: the goal, what it's for, and its milestones."""

    goal: str = ""
    summary: str = ""
    milestones: list[DraftMilestone] = field(default_factory=list)
    loose: list[DraftStep] = field(default_factory=list)
    """Steps before the first milestone (only a quest made some other way has them)."""

    @property
    def steps(self) -> list[DraftStep]:
        """Return every step, in order."""
        return [*self.loose, *(step for m in self.milestones for step in m.steps)]


def new_draft() -> Draft:
    """Return a draft to start from: one milestone, with a line for its first step."""
    return Draft(milestones=[DraftMilestone(steps=[DraftStep()])])


def _draft_step(step: Step) -> DraftStep:
    return DraftStep(step.title, step.id, step.done is not None)


def draft_of(state: QuestState) -> Draft:
    """Return a quest on the board as a draft, to reshape it."""
    draft = Draft(state.quest.title, state.quest.summary)
    for stage in state.stages:
        steps = [_draft_step(step) for step in stage.steps]
        if stage.milestone:
            draft.milestones.append(
                DraftMilestone(stage.name, steps, stage.due, stage.track, stage.critical)
            )
        else:
            draft.loose += steps
    return draft


def _steps(steps: list[DraftStep]) -> list[DraftStep]:
    return [
        DraftStep(clean_step_title(step.title), step.id, step.done)
        for step in steps
        if step.title.strip()
    ]


def checked(draft: Draft) -> Draft:
    """Return ``draft`` tidied, blank steps left out.

    Raises:
        UserError: if the goal is missing, a milestone has no name, two share one,
            a milestone has no steps, there are too many steps, or anything's too long.
    """
    if not draft.goal.strip():
        raise UserError("Say what the goal is first: it's the quest's name.")
    tidy = Draft(clean_quest_title(draft.goal), clean_summary(draft.summary))
    tidy.loose = _steps(draft.loose)
    seen: set[str] = set()
    for number, milestone in enumerate(draft.milestones, start=1):
        name = clean_stage(milestone.name)
        if not name:
            raise UserError(f"Give milestone {number} a name.")
        if name.casefold() in seen:
            raise UserError(f"Two milestones are called “{name}”: give each its own name.")
        seen.add(name.casefold())
        steps = _steps(milestone.steps)
        if not steps:
            raise UserError(f"Give the milestone “{name}” a step.")
        tidy.milestones.append(
            DraftMilestone(name, steps, milestone.due, milestone.track, milestone.critical)
        )
    if len(tidy.steps) > MAX_STEPS:
        raise UserError(f"A quest can have at most {MAX_STEPS} steps.")
    return tidy


def settings_of(draft: Draft) -> dict[str, StageSetting]:
    """Return what's set on each milestone of a (checked) draft, by name."""
    return {m.name: StageSetting(m.due, m.track, m.critical) for m in draft.milestones}


def plan_of_draft(draft: Draft) -> QuestPlan:
    """Return a (checked) draft as a new quest's plan."""
    plan = QuestPlan(draft.goal, draft.summary)
    if draft.loose:
        plan.stages.append(StagePlan("", [StepPlan(step.title) for step in draft.loose]))
    plan.stages += [
        StagePlan(
            m.name,
            [StepPlan(step.title) for step in m.steps],
            StageSetting(m.due, m.track, m.critical),
        )
        for m in draft.milestones
    ]
    return plan


def losing(state: QuestState, draft: Draft) -> list[Step]:
    """Return the ticked steps of ``state`` that reshaping it to ``draft`` would delete."""
    kept = {step.id for step in draft.steps if step.id is not None and step.title.strip()}
    return [step for step in state.steps if step.done is not None and step.id not in kept]
