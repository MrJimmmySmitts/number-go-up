"""Quest files: a quest as a Markdown checklist, to import, export and write by hand.

A quest file (``.quest.md``) looks like this::

    # Launch the coffee cart
    From a business plan to the first weekend's trading.

    ## M0 Advice and groundwork {critical, cart, due 2027-01-15}
    - [ ] Book a free mentor session
      One-on-one, 45 minutes, free.
      > Rang them on Monday: call back Thursday.
    - [x] Critical: Order the credit reports
    - [ ] Checkpoint: Top 10 questions written

The first line is the quest's title (``# ...``); any lines after it, before the
first milestone or step, say what it's for. Each ``## ...`` heading starts a
milestone (deeper headings too); steps before the first milestone have none. A
milestone's heading may end with its settings in braces: ``critical`` (the
milestones after it on its track wait until it's reached), a track (one word)
and ``due`` a day. A step is a bullet (``-``, ``*``, ``+`` or ``1.``), with
``[ ]`` or ``[x]`` if it's done. Its words may start with ``Checkpoint:`` (or
``Milestone:``, or ``!`` as older files have it) for its stage's milestone step,
locked until the rest of the stage is done, and ``Critical:`` for a step done in
order, locked until the steps above it are done; both may be given. The indented
lines under it are its details, and those starting ``>`` your own notes on it.
Blank lines and ``<!-- ... -->`` comment lines are skipped.

A file comes from outside, so :func:`read_quest_file` checks everything: its
size, that it's UTF-8 text, the number of steps and every field's length. It
refuses anything else with a :class:`QuestFileError` naming the line.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date

from numbergoup.domain.errors import UserError
from numbergoup.domain.quest_board import (
    MAX_STEPS,
    QuestState,
    clean_details,
    clean_notes,
    clean_quest_title,
    clean_stage,
    clean_step_title,
    clean_summary,
)
from numbergoup.domain.quest_stages import StageSetting, clean_track

MAX_FILE_BYTES = 256 * 1024
SUFFIX = ".quest.md"
TOO_BIG = f"That file is too big for a quest (over {MAX_FILE_BYTES // 1024} KB)."

_STAGE = re.compile(r"#{2,6}\s+(.*?)(?:\s*\{([^{}]*)\})?")
_MILESTONE = re.compile(r"(?:!\s*|(?:checkpoint|milestone|gate)\s*:\s*)(.+)", re.IGNORECASE)
"""How a milestone step is marked (``!`` and ``Gate:`` as older files have it)."""
_CRITICAL = re.compile(r"critical\s*:\s*(.+)", re.IGNORECASE)
CRITICAL = "critical"
"""The word, in a milestone heading's braces, that makes it critical."""
MILESTONE_MARK = "Checkpoint: "
CRITICAL_MARK = "Critical: "
_DUE = re.compile(r"due:?\s*(\d{4}-\d{2}-\d{2})", re.IGNORECASE)
_STEP = re.compile(r"(?:[-*+]|\d{1,3}[.)])\s+(?:\[([ xX])\]\s*)?(.*)")
_COMMENT = re.compile(r"<!--.*-->")


class QuestFileError(UserError):
    """A quest file that can't be read, with the reason (and line) to show."""


@dataclass
class StepPlan:
    """A step as written in a file."""

    title: str
    details: str = ""
    done: bool = False
    notes: str = ""
    milestone: bool = False
    critical: bool = False


@dataclass
class StagePlan:
    """A stage as written in a file: its name, steps and settings."""

    name: str
    steps: list[StepPlan] = field(default_factory=list)
    setting: StageSetting = field(default_factory=StageSetting)


@dataclass
class QuestPlan:
    """A whole quest as written in a file."""

    title: str
    summary: str = ""
    stages: list[StagePlan] = field(default_factory=list)

    @property
    def step_count(self) -> int:
        """Return how many steps it has."""
        return sum(len(stage.steps) for stage in self.stages)


def _checked(line: int, clean: Callable[[str], str], text: str) -> str:
    try:
        return clean(text)
    except UserError as error:
        raise QuestFileError(f"Line {line}: {error}") from None


def _setting(line: int, text: str) -> StageSetting:
    """Read a stage heading's ``{critical, track, due 2027-01-15}``."""
    due: date | None = None
    track = ""
    critical = False
    for item in (part.strip() for part in text.split(",")):
        if not item:
            continue
        if item.casefold() == CRITICAL:
            critical = True
        elif when := _DUE.fullmatch(item):
            try:
                due = date.fromisoformat(when[1])
            except ValueError:
                raise QuestFileError(f"Line {line}: {when[1]} isn't a day.") from None
        else:
            track = _checked(line, clean_track, item)
    return StageSetting(due, track, critical)


def _marks(title: str) -> tuple[str, bool, bool]:
    """Return a step's words without its marks, and if it's a milestone and critical."""
    milestone = critical = False
    while True:
        if not milestone and (found := _MILESTONE.fullmatch(title)):
            milestone, title = True, found[1]
        elif not critical and (found := _CRITICAL.fullmatch(title)):
            critical, title = True, found[1]
        else:
            return title, milestone, critical


def _heading(stage: StagePlan, index: int) -> str | None:
    """Return a stage's heading line, with its settings (``None`` for a first stage with none)."""
    if not stage.name and not index and stage.setting.empty:
        return None  # only the first stage can go without a heading
    settings = [CRITICAL] if stage.setting.critical and stage.name else []
    settings += [stage.setting.track] if stage.setting.track else []
    if stage.setting.due:
        settings.append(f"due {stage.setting.due.isoformat()}")
    braces = f" {{{', '.join(settings)}}}" if settings else ""
    return f"## {stage.name or 'More steps'}{braces}"


class _Reader:
    """Reads a quest file's lines one by one into a :class:`QuestPlan`."""

    def __init__(self) -> None:
        self.plan: QuestPlan | None = None
        self.summary: list[str] = []
        self.details: list[str] = []
        self.notes: list[str] = []
        self.step: StepPlan | None = None
        self.step_line = 0

    def _close_step(self) -> None:
        if self.step is not None:
            self.step.details = _checked(self.step_line, clean_details, "\n".join(self.details))
            self.step.notes = _checked(self.step_line, clean_notes, "\n".join(self.notes))
        self.step, self.details, self.notes = None, [], []

    def _stage(self) -> StagePlan:
        assert self.plan is not None
        if not self.plan.stages:
            self.plan.stages.append(StagePlan(""))
        return self.plan.stages[-1]

    def line(self, number: int, raw: str) -> None:
        text = raw.strip()
        if not text or _COMMENT.fullmatch(text):
            return
        if self.plan is None:
            if not text.startswith("# "):
                raise QuestFileError(f"Line {number}: a quest file starts with “# its title”.")
            self.plan = QuestPlan(_checked(number, clean_quest_title, text[2:]))
            return
        indented = raw[:1] in (" ", "\t")
        if indented and self.step is not None:
            if text.startswith(">"):
                self.notes.append(text[1:].strip())
            else:
                self.details.append(text)
            return
        if stage := _STAGE.fullmatch(text):
            self._close_step()
            name = _checked(number, clean_stage, stage[1])
            self.plan.stages.append(StagePlan(name, setting=_setting(number, stage[2] or "")))
            return
        if step := _STEP.fullmatch(text):
            self._close_step()
            if self.plan.step_count >= MAX_STEPS:
                raise QuestFileError(f"A quest can have at most {MAX_STEPS} steps.")
            title, milestone, critical = _marks(step[2])
            self.step = StepPlan(
                _checked(number, clean_step_title, title),
                done=step[1] in ("x", "X"),
                milestone=milestone,
                critical=critical,
            )
            self.step_line = number
            self._stage().steps.append(self.step)
            return
        if not self.plan.stages and not text.startswith("#"):
            self.summary.append(text)
            return
        raise QuestFileError(
            f"Line {number}: expected a “## milestone”, a “- [ ] step” "
            "or a step's indented details."
        )

    def finish(self) -> QuestPlan:
        if self.plan is None:
            raise QuestFileError("That quest file is empty.")
        self._close_step()
        self.plan.summary = _checked(2, clean_summary, " ".join(self.summary))
        self.plan.stages = [stage for stage in self.plan.stages if stage.steps]
        if not self.plan.stages:
            raise QuestFileError("That quest file has no steps (“- [ ] a step”).")
        return self.plan


def read_quest_text(text: str) -> QuestPlan:
    """Read a quest file's text (``QuestFileError`` if it isn't one)."""
    if "\x00" in text:
        raise QuestFileError("That isn't a text file.")
    reader = _Reader()
    for number, raw in enumerate(text.splitlines(), start=1):
        reader.line(number, raw)
    return reader.finish()


def read_quest_file(data: bytes) -> QuestPlan:
    """Read a quest file's bytes: at most :data:`MAX_FILE_BYTES` of UTF-8 text."""
    if len(data) > MAX_FILE_BYTES:
        raise QuestFileError(TOO_BIG)
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise QuestFileError("That isn't a quest file: it isn't UTF-8 text.") from None
    return read_quest_text(text)


def write_quest(plan: QuestPlan) -> str:
    """Return ``plan`` as a quest file's text, which :func:`read_quest_text` reads back."""
    lines = [f"# {plan.title}"]
    if plan.summary:
        lines.append(plan.summary)
    for index, stage in enumerate(plan.stages):
        lines.append("")
        if (heading := _heading(stage, index)) is not None:
            lines.append(heading)
        for step in stage.steps:
            marks = (CRITICAL_MARK if step.critical else "") + (
                MILESTONE_MARK if step.milestone else ""
            )
            lines.append(f"- [{'x' if step.done else ' '}] {marks}{step.title}")
            lines += [f"  {line}" for line in step.details.splitlines() if line.strip()]
            lines += [f"  > {line}" for line in step.notes.splitlines()]
    return "\n".join(lines) + "\n"


def plan_of(state: QuestState) -> QuestPlan:
    """Return a quest as it stands, to export as a file."""
    return QuestPlan(
        state.quest.title,
        state.quest.summary,
        [
            StagePlan(
                stage.name,
                [
                    StepPlan(
                        s.title, s.details, s.done is not None, s.notes, s.milestone, s.critical
                    )
                    for s in stage.steps
                ],
                StageSetting(stage.due, stage.track, stage.critical),
            )
            for stage in state.stages
        ],
    )


def file_name(title: str) -> str:
    """Return a safe file name for a quest called ``title``."""
    stem = re.sub(r"[^A-Za-z0-9]+", "-", title).strip("-").lower()[:60] or "quest"
    return stem + SUFFIX
