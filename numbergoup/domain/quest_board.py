"""The Quest Board's quests: a list of steps towards something big, in stages.

A quest ("Launch the coffee cart") is a title, a line or two saying what it's for,
and its steps in order, each in a stage ("M0 Advice and groundwork"). A step can
carry details (where to look, who to ask) and is done or not. Stages are the
steps' own: a stage is there while it has steps, in the order its first step
comes.

Ticking a step off earns :data:`STEP_XP`; finishing every step of a stage earns
:data:`STAGE_BONUS` more, and of the whole quest :data:`QUEST_BONUS`. The XP is
worked out from the steps as they are, so un-ticking a step takes it back.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from numbergoup.domain.errors import UserError
from numbergoup.domain.text import clean_text

MAX_QUEST_TITLE = 80
MAX_SUMMARY = 300
MAX_STAGE = 80
MAX_STEP_TITLE = 200
MAX_DETAILS = 1000
MAX_STEPS = 400
"""The most steps one quest may have (an imported file with more is refused)."""

STEP_XP = 15
STAGE_BONUS = 40
QUEST_BONUS = 150


@dataclass(frozen=True)
class Quest:
    """A quest's own fields; its steps refer to it by :attr:`uid`."""

    id: int
    uid: str
    title: str
    summary: str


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


@dataclass(frozen=True)
class Stage:
    """A stage's name and its steps, in order."""

    name: str
    steps: tuple[Step, ...]

    @property
    def finished(self) -> bool:
        """Return whether every step is done."""
        return all(step.done is not None for step in self.steps)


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
    def next_step(self) -> Step | None:
        """Return the first step still to do, or ``None``."""
        return next((step for step in self.steps if step.done is None), None)

    @property
    def xp(self) -> int:
        """Return the XP it has earned so far."""
        return quest_xp(self.stages)


def finishing(state: QuestState, step_id: int) -> str | None:
    """Return what ticking ``step_id`` off finishes: ``"quest"``, ``"stage"`` or ``None``."""
    left = [step for step in state.steps if step.done is None]
    if [step.id for step in left] == [step_id]:
        return "quest"
    for stage in state.stages:
        if any(step.id == step_id for step in stage.steps):
            rest = [step for step in stage.steps if step.done is None]
            return "stage" if [step.id for step in rest] == [step_id] else None
    return None


def group_steps(steps: list[Step]) -> tuple[Stage, ...]:
    """Group ``steps`` (in any order) into stages, each in the order of its first step."""
    stages: dict[str, list[Step]] = {}
    for step in sorted(steps, key=lambda step: (step.position, step.id)):
        stages.setdefault(step.stage, []).append(step)
    return tuple(Stage(name, tuple(found)) for name, found in stages.items())


def quest_xp(stages: tuple[Stage, ...]) -> int:
    """Return the XP earned by ``stages``' steps: each done step, finished stages and quest."""
    done = sum(step.done is not None for stage in stages for step in stage.steps)
    finished = [stage for stage in stages if stage.steps and stage.finished]
    whole = bool(finished) and len(finished) == len(stages)
    return done * STEP_XP + len(finished) * STAGE_BONUS + (QUEST_BONUS if whole else 0)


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
    """Tidy a stage's name; it may be empty (``UserError`` if too long)."""
    return clean_text(text, "A stage's name", MAX_STAGE) if text.strip() else ""


def clean_step_title(text: str) -> str:
    """Tidy a step's title (``UserError`` if empty or too long)."""
    return clean_text(text, "A step", MAX_STEP_TITLE)


def clean_details(text: str) -> str:
    """Tidy a step's details, keeping its lines; it may be empty (``UserError`` if too long)."""
    lines = [" ".join(line.split()) for line in text.strip().splitlines()]
    cleaned = "\n".join(lines).strip()
    if len(cleaned) > MAX_DETAILS:
        raise UserError(
            f"A step's details are too long (the limit is {MAX_DETAILS:,} characters)."
        )
    return cleaned
