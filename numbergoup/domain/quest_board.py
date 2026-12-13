"""The Quest Board's quests: a list of steps towards something big, in milestones.

A quest ("Launch the coffee cart") is a title, a line or two saying what it's for,
and its steps in order, each in a milestone ("M0 Advice and groundwork"); the
code calls a milestone a *stage*, as the stored data does. A step can carry
details (where to look, who to ask) and your own notes, and is done or not. Stages
are the steps' own: a stage is there while it has steps, in the order its first
step comes. Steps before the first named stage are in one with no name, which is
no milestone.

A milestone is reached when every step in it is done, and it's a checkpoint: the
milestones after it on the same track stay sealed, and their steps can't be
ticked, until it's reached. A track ("cart", "it") is a road of its own, so
milestones on different tracks don't hold each other back. A stage can have a
day to reach it by and a track (see :mod:`numbergoup.domain.quest_stages`).

Ticking a step off earns :data:`STEP_XP`; reaching a milestone earns
:data:`STAGE_BONUS`, and finishing the whole quest :data:`QUEST_XP_PER_STEP` for
each of its steps (at least :data:`QUEST_BONUS`), so a long quest pays more at the
end. The XP is worked out from the steps as they are, so un-ticking a step takes
it back.

Steps once had checkpoints of their own (the stored ``gate`` column, kept for older
devices that sync): they are plain steps now.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date

from numbergoup.domain.errors import UserError
from numbergoup.domain.quest_stages import StageSetting
from numbergoup.domain.text import clean_text

MAX_QUEST_TITLE = 80
MAX_SUMMARY = 300
MAX_STAGE = 80
MAX_STEP_TITLE = 200
MAX_DETAILS = 1000
MAX_NOTES = 2000
MAX_STEPS = 400
"""The most steps one quest may have (an imported file with more is refused)."""

STEP_XP = 15
STAGE_BONUS = 40
QUEST_BONUS = 150
QUEST_XP_PER_STEP = 5


@dataclass(frozen=True)
class Quest:
    """A quest's own fields; its steps refer to it by :attr:`uid`."""

    id: int
    uid: str
    title: str
    summary: str
    settings: Mapping[str, StageSetting] = field(default_factory=dict)
    """What's set on its stages, by stage name."""


@dataclass(frozen=True)
class Step:
    """One step of a quest, in a stage, at a place among the quest's steps."""

    id: int
    stage: str
    position: float
    title: str
    details: str
    done: date | None
    """The day it was ticked off, or ``None`` while it's still to do."""
    notes: str = ""
    """Your own notes on it (the details are the quest's)."""


@dataclass(frozen=True)
class Stage:
    """A stage's name and its steps, in order: a milestone, if it has a name."""

    name: str
    steps: tuple[Step, ...]
    due: date | None = None
    """The day to reach it by, if one is set."""
    track: str = ""
    """The track it's on (``""`` for none)."""
    sealed: bool = False
    """Whether an earlier milestone on its track is still to reach."""

    @property
    def finished(self) -> bool:
        """Return whether every step is done (for a milestone: whether it's reached)."""
        return all(step.done is not None for step in self.steps)

    @property
    def milestone(self) -> bool:
        """Return whether it's a milestone (it has a name), sealing those after it."""
        return bool(self.name)


@dataclass(frozen=True)
class QuestState:
    """A quest with its steps, grouped in stages, and how far along it is."""

    quest: Quest
    stages: tuple[Stage, ...]

    @property
    def steps(self) -> tuple[Step, ...]:
        """Return every step, in order."""
        return tuple(step for stage in self.stages for step in stage.steps)

    @property
    def done(self) -> int:
        """Return how many steps are done."""
        return sum(step.done is not None for step in self.steps)

    @property
    def total(self) -> int:
        """Return how many steps there are."""
        return len(self.steps)

    @property
    def fraction(self) -> float:
        """Return how far along it is, 0 to 1 (0 with no steps)."""
        return self.done / self.total if self.total else 0.0

    @property
    def finished(self) -> bool:
        """Return whether it has steps and all are done."""
        return bool(self.total) and self.done == self.total

    @property
    def finished_on(self) -> date | None:
        """Return the day its last step was ticked off, once it's finished."""
        if not self.finished:
            return None
        return max(step.done for step in self.steps if step.done is not None)

    @property
    def next_step(self) -> Step | None:
        """Return the first step still to do, or ``None``."""
        return next((step for step in self.steps if step.done is None), None)

    @property
    def current_stage(self) -> Stage | None:
        """Return the first stage with a step still to do, or ``None`` once it's finished."""
        return next((stage for stage in self.stages if not stage.finished), None)

    @property
    def xp(self) -> int:
        """Return the XP it has earned so far."""
        return quest_xp(self.stages)


def finishing(state: QuestState, step_id: int) -> str | None:
    """Return what ticking ``step_id`` off finishes: ``"quest"``, ``"stage"`` or ``None``.

    ``"stage"`` is a milestone reached (or the steps with no milestone all done).
    """
    left = [step for step in state.steps if step.done is None]
    if [step.id for step in left] == [step_id]:
        return "quest"
    for stage in state.stages:
        if any(step.id == step_id for step in stage.steps):
            rest = [step for step in stage.steps if step.done is None]
            return "stage" if [step.id for step in rest] == [step_id] else None
    return None


def group_steps(
    steps: list[Step], settings: Mapping[str, StageSetting] | None = None
) -> tuple[Stage, ...]:
    """Group ``steps`` (in any order) into stages, each in the order of its first step.

    Each stage gets its ``settings`` (by name), and is sealed if an earlier
    milestone on its track isn't reached yet.
    """
    grouped: dict[str, list[Step]] = {}
    for step in sorted(steps, key=lambda step: (step.position, step.id)):
        grouped.setdefault(step.stage, []).append(step)
    settings = settings or {}
    stages = []
    waiting: set[str] = set()
    """The tracks with a milestone still to reach, so far."""
    for name, found in grouped.items():
        setting = settings.get(name, StageSetting())
        stage = Stage(name, tuple(found), setting.due, setting.track, setting.track in waiting)
        stages.append(stage)
        if stage.milestone and not stage.finished:
            waiting.add(stage.track)
    return tuple(stages)


def quest_bonus(steps: int) -> int:
    """Return the bonus for finishing a quest of ``steps`` steps: more for a longer one."""
    return max(QUEST_BONUS, QUEST_XP_PER_STEP * steps)


def quest_xp(stages: tuple[Stage, ...]) -> int:
    """Return the XP earned by ``stages``' steps.

    That's each done step, each finished stage, and the whole quest.
    """
    steps = [step for stage in stages for step in stage.steps]
    done = [step for step in steps if step.done is not None]
    finished = [stage for stage in stages if stage.steps and stage.finished]
    whole = bool(finished) and len(finished) == len(stages)
    return (
        len(done) * STEP_XP
        + len(finished) * STAGE_BONUS
        + (quest_bonus(len(steps)) if whole else 0)
    )


def sealing(state: QuestState, step_id: int) -> Stage | None:
    """Return the milestone that keeps ``step_id`` from being ticked, or ``None``."""
    stage = next((s for s in state.stages if any(step.id == step_id for step in s.steps)), None)
    if stage is None or not stage.sealed:
        return None
    return next(
        s for s in state.stages if s.milestone and not s.finished and s.track == stage.track
    )


def order_quests(states: list[QuestState]) -> list[QuestState]:
    """Return quests under way first (furthest along first), then new ones, then finished."""

    def key(state: QuestState) -> tuple[int, float, str]:
        group = 2 if state.finished else (0 if state.done else 1)
        return group, -state.fraction, state.quest.title.casefold()

    return sorted(states, key=key)


def clean_quest_title(text: str) -> str:
    """Tidy a quest's title (``UserError`` if empty or too long)."""
    return clean_text(text, "A quest's title", MAX_QUEST_TITLE)


def clean_summary(text: str) -> str:
    """Tidy what a quest is for; it may be empty (``UserError`` if too long)."""
    return clean_text(text, "What it's for", MAX_SUMMARY) if text.strip() else ""


def clean_stage(text: str) -> str:
    """Tidy a milestone's name; it may be empty (``UserError`` if too long)."""
    return clean_text(text, "A milestone's name", MAX_STAGE) if text.strip() else ""


def clean_step_title(text: str) -> str:
    """Tidy a step's title (``UserError`` if empty or too long)."""
    return clean_text(text, "A step", MAX_STEP_TITLE)


def clean_notes(text: str) -> str:
    """Tidy a step's notes, keeping their lines; they may be empty (``UserError`` if too long)."""
    cleaned = "\n".join(line.rstrip() for line in text.strip().splitlines()).strip()
    if len(cleaned) > MAX_NOTES:
        raise UserError(f"A step's notes are too long (the limit is {MAX_NOTES:,} characters).")
    return cleaned


def clean_details(text: str) -> str:
    """Tidy a step's details, keeping its lines; it may be empty (``UserError`` if too long)."""
    lines = [" ".join(line.split()) for line in text.strip().splitlines()]
    cleaned = "\n".join(lines).strip()
    if len(cleaned) > MAX_DETAILS:
        raise UserError(
            f"A step's details are too long (the limit is {MAX_DETAILS:,} characters)."
        )
    return cleaned
