"""The Quest Board's quests: a list of steps towards something big, in milestones.

A quest ("Launch the coffee cart") is a title, a line or two saying what it's for,
and its steps in order, each in a milestone ("M0 Advice and groundwork"); the
code calls a milestone a *stage*, as the stored data does. A step can carry
details (where to look, who to ask) and your own notes, and is done or not. Stages
are the steps' own: a stage is there while it has steps, in the order its first
step comes. Steps before the first named stage are in one with no name, which is
no milestone.

A milestone is reached when every step in it is done. Steps can be ticked in
any order, with three exceptions (see :func:`lock`), each a :class:`Lock`:

- A *milestone step* (a stage's checkpoint, such as "Name cleared, ABN in hand")
  stays locked until the other steps in its stage are done.
- A *critical step* is done in order: it stays locked until every step above it
  in its stage is done.
- A *critical milestone* must be reached first: the stages after it on the same
  track stay sealed, and their steps locked, until it's reached. A track ("cart",
  "it") is a road of its own, so milestones on different tracks don't hold each
  other back.

A stage can have a day to reach it by, a track, and be critical (see
:mod:`numbergoup.domain.quest_stages`).

Ticking a step off earns :data:`STEP_XP`; reaching a milestone earns
:data:`STAGE_BONUS`, and finishing the whole quest :data:`QUEST_XP_PER_STEP` for
each of its steps (at least :data:`QUEST_BONUS`), so a long quest pays more at the
end. The XP is worked out from the steps as they are, so un-ticking a step takes
it back. A step another quest has claimed (:mod:`numbergoup.domain.quest_claims`)
pays nothing, and a milestone or quest none of whose steps paid pays no bonus.

A milestone step is stored in the steps' ``gate`` column (once a checkpoint, which
older devices still sync), a critical one in ``critical``.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date
from enum import Enum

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
    milestone: bool = False
    """Whether it's its stage's milestone step, locked until the rest of the stage is done."""
    critical: bool = False
    """Whether it's done in order, locked until the steps above it in its stage are done."""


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
    """Whether an earlier critical milestone on its track is still to reach."""
    critical: bool = False
    """Whether it must be reached before the milestones after it on its track open."""

    @property
    def finished(self) -> bool:
        """Return whether every step is done (for a milestone: whether it's reached)."""
        return all(step.done is not None for step in self.steps)

    @property
    def milestone(self) -> bool:
        """Return whether it's a milestone (it has a name)."""
        return bool(self.name)


@dataclass(frozen=True)
class QuestState:
    """A quest with its steps, grouped in stages, and how far along it is."""

    quest: Quest
    stages: tuple[Stage, ...]
    unpaid: frozenset[int] = frozenset()
    """The done steps that pay nothing: another quest claimed them first."""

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
        """Return the first step still to do that isn't locked (else the first to do).

        ``None`` once every step is done.
        """
        left = [step for step in self.steps if step.done is None]
        return next((step for step in left if lock(self, step.id) is None), next(iter(left), None))

    @property
    def current_stage(self) -> Stage | None:
        """Return the first stage with a step still to do, or ``None`` once it's finished."""
        return next((stage for stage in self.stages if not stage.finished), None)

    @property
    def xp(self) -> int:
        """Return the XP it has earned so far."""
        return quest_xp(self.stages, self.unpaid)

    @property
    def pays_bonus(self) -> bool:
        """Return whether finishing it pays its bonus (and prize box): a step in it paid."""
        return _any_paid(self.steps, self.unpaid)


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
    critical milestone on its track isn't reached yet.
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
        stage = Stage(
            name,
            tuple(found),
            setting.due,
            setting.track,
            setting.track in waiting,
            setting.critical and bool(name),
        )
        stages.append(stage)
        if stage.critical and not stage.finished:
            waiting.add(stage.track)
    return tuple(stages)


def quest_bonus(steps: int) -> int:
    """Return the bonus for finishing a quest of ``steps`` steps: more for a longer one."""
    return max(QUEST_BONUS, QUEST_XP_PER_STEP * steps)


def _any_paid(steps: Iterable[Step], unpaid: frozenset[int]) -> bool:
    """Return whether any of ``steps`` is done and paid (not claimed by another quest)."""
    return any(step.done is not None and step.id not in unpaid for step in steps)


def quest_xp(stages: tuple[Stage, ...], unpaid: frozenset[int] = frozenset()) -> int:
    """Return the XP earned by ``stages``' steps, leaving out the ``unpaid`` ones.

    That's each done step, each finished stage, and the whole quest; a stage or quest
    none of whose steps paid pays no bonus.
    """
    steps = [step for stage in stages for step in stage.steps]
    done = [step for step in steps if step.done is not None and step.id not in unpaid]
    finished = [stage for stage in stages if stage.steps and stage.finished]
    whole = bool(finished) and len(finished) == len(stages)
    bonuses = [stage for stage in finished if _any_paid(stage.steps, unpaid)]
    return (
        len(done) * STEP_XP
        + len(bonuses) * STAGE_BONUS
        + (quest_bonus(len(steps)) if whole and _any_paid(steps, unpaid) else 0)
    )


class LockKind(Enum):
    """Why a step can't be ticked yet."""

    SEALED = "sealed"
    """Its stage waits on an earlier critical milestone on its track."""
    MILESTONE = "milestone"
    """It's a milestone step, and the rest of its stage isn't done."""
    CRITICAL = "critical"
    """It's critical, and steps above it in its stage aren't done."""


@dataclass(frozen=True)
class Lock:
    """What keeps a step from being ticked, and what's to do first."""

    kind: LockKind
    waiting: tuple[Step, ...]
    """The steps still to do first."""
    stage: Stage
    """The milestone that seals it, for :attr:`LockKind.SEALED`; else its own stage."""

    @property
    def text(self) -> str:
        """Return why it's locked and what to do first, to show and to refuse a tick with."""
        first = f"“{self.waiting[0].title}”"
        count = len(self.waiting)
        if self.kind is LockKind.SEALED:
            return f"Sealed: reach the critical milestone “{self.stage.name}” first."
        if self.kind is LockKind.MILESTONE:
            rest = first if count == 1 else f"the other {count} steps in it"
            return f"Locked: the milestone opens once {rest} {'is' if count == 1 else 'are'} done."
        above = first if count == 1 else f"the {count} steps above it"
        return f"Critical: done in order, after {above}."


def _place(state: QuestState, step_id: int) -> tuple[Stage, int] | None:
    """Return the stage ``step_id`` is in and its place there, or ``None`` if it isn't."""
    for stage in state.stages:
        for index, step in enumerate(stage.steps):
            if step.id == step_id:
                return stage, index
    return None


def _left(steps: Iterable[Step]) -> tuple[Step, ...]:
    return tuple(step for step in steps if step.done is None)


def _seal(state: QuestState, stage: Stage) -> Lock:
    """Return the lock on a sealed ``stage``: the first critical milestone still to reach."""
    first = next(
        s for s in state.stages if s.critical and not s.finished and s.track == stage.track
    )
    return Lock(LockKind.SEALED, _left(first.steps), first)


def _milestone_waits(stage: Stage, index: int) -> tuple[Step, ...]:
    """Return what the milestone step at ``index`` waits for: the rest of its stage.

    Not a milestone step below it, or two would wait on each other.
    """
    return _left(
        step
        for at, step in enumerate(stage.steps)
        if at != index and (at < index or not step.milestone)
    )


def lock(state: QuestState, step_id: int) -> Lock | None:
    """Return what keeps ``step_id`` (still to do) from being ticked, or ``None``.

    A sealed stage comes first, then a milestone step's stage, then a critical
    step's steps above it. A done step, or one that isn't there, has no lock.
    """
    found = _place(state, step_id)
    if found is None:
        return None
    stage, index = found
    step = stage.steps[index]
    if step.done is not None:
        return None
    if stage.sealed:
        return _seal(state, stage)
    waiting = _milestone_waits(stage, index) if step.milestone else ()
    if waiting:
        return Lock(LockKind.MILESTONE, waiting, stage)
    waiting = _left(stage.steps[:index]) if step.critical else ()
    return Lock(LockKind.CRITICAL, waiting, stage) if waiting else None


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
