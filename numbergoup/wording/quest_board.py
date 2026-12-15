"""How the Quest Board reads, on the desktop and the phone alike."""

from __future__ import annotations

import re

from numbergoup.domain.progress import Outcome
from numbergoup.domain.quest_board import Lock, QuestState, Stage, Step
from numbergoup.domain.quest_file import QuestPlan

TITLE = "Quest Board"
SUBTITLE = "big jobs, step by step"
NO_QUESTS = (
    "No quests yet. Craft one, add one from the Quest Tome, or import a quest file "
    "(.quest.md), such as one made from a guide."
)
NO_STEPS = "No steps yet: add the first with + Step."
NEW_STAGE = "Steps"
"""The heading of a quest's steps that are in no milestone."""


def share_text(state: QuestState) -> str:
    """Return how many steps are done, such as ``4 / 12``."""
    return f"{state.done} / {state.total}"


def progress_text(state: QuestState) -> str:
    """Return how far along a quest is, such as ``4 of 12 steps · 135 XP earned``."""
    steps = "1 step" if state.total == 1 else f"{state.total} steps"
    earned = f" · {state.xp:,} XP earned" if state.xp else ""
    return f"{state.done} of {steps}{earned}"


def next_text(state: QuestState) -> str:
    """Return what's next, such as ``Next: Call the council``, or that it's finished."""
    if state.finished_on is not None:
        return f"🏆 Finished {state.finished_on.day} {state.finished_on:%b %Y}"
    step = state.next_step
    return NO_STEPS if step is None else f"Next: {step.title}"


def trophies_text(states: list[QuestState]) -> str:
    """Return the trophies won, such as ``🏆 2 quests finished``, or the board's subtitle."""
    won = sum(state.finished for state in states)
    if not won:
        return SUBTITLE
    return f"🏆 {won} quest finished" if won == 1 else f"🏆 {won} quests finished"


def plan_text(plan: QuestPlan) -> str:
    """Return a quest file's size, such as ``20 steps in 4 milestones``."""
    stages = sum(1 for stage in plan.stages if stage.steps and stage.name)
    steps = "1 step" if plan.step_count == 1 else f"{plan.step_count} steps"
    if not stages:
        return steps
    return f"{steps} in {stages} milestone" + ("" if stages == 1 else "s")


def stage_text(stage: Stage) -> str:
    """Return a milestone's heading with its count and settings.

    Such as ``M3 Find the trailer · 2 / 8 · critical · cart · by 1 Feb 2027``, with
    ``🔒`` first while an earlier critical milestone seals it, and ``◆`` once it's reached.
    """
    done = sum(step.done is not None for step in stage.steps)
    parts = [f"{stage.name or NEW_STAGE}", f"{done} / {len(stage.steps)}"]
    if stage.critical:
        parts.append("critical")
    if stage.track:
        parts.append(stage.track)
    if stage.due:
        parts.append(f"by {stage.due.day} {stage.due:%b %Y}")
    mark = "🔒 " if stage.sealed else ("◆ " if stage.milestone and stage.finished else "")
    return mark + " · ".join(parts)


CRAFT = "Quest Craft"
CRAFT_HINT = (
    "Set the goal, then the milestones on the way to it and the steps to each. Steps "
    "can be done in any order; on the quest's page, mark a step as its milestone's "
    "checkpoint or as critical (done in order), and a milestone as critical."
)
RECRAFT_HINT = (
    "Rename it, add or remove milestones and steps. What's ticked stays ticked; a "
    "ticked step you remove takes its XP with it."
)
TOME = "Quest Tome"
TOME_HINT = (
    "Ready-made quests for big jobs many people share. Add one to make it yours: change, add "
    "or delete any step."
)
MILESTONE = "Milestone"
MAIN_QUEST = "Main Quest"
SEALED_HINT = "Sealed until the critical milestone before it is reached."
CRITICAL_STAGE_HINT = "Critical: the milestones after it on its track open once it's reached."
MILESTONE_STEP = "Milestone step"
MILESTONE_STEP_HINT = "The milestone itself: it opens once the rest of its milestone is done."
CRITICAL_STEP = "Critical"
CRITICAL_STEP_HINT = "Done in order: it opens once the steps above it are done."


def stage_hints(stage: Stage) -> tuple[str, ...]:
    """Return the lines saying whether a milestone is sealed, and if it's critical."""
    return tuple(
        hint
        for hint, shown in ((SEALED_HINT, stage.sealed), (CRITICAL_STAGE_HINT, stage.critical))
        if shown
    )


def step_title(step: Step, lock: Lock | None) -> str:
    """Return a step's title with its marks, such as ``🔒 ‼ ◆ Name cleared``.

    ``🔒`` while it's locked, ``‼`` if it's critical, ``◆`` if it's a milestone step.
    """
    marks = ("🔒" if lock is not None else "", "‼" if step.critical else "",
             "◆" if step.milestone else "")  # fmt: skip
    return " ".join([*(mark for mark in marks if mark), step.title])


def step_hints(step: Step, lock: Lock | None) -> tuple[str, ...]:
    """Return the lines saying what a step's marks mean, its lock's reason first."""
    hints = [lock.text] if lock is not None else []
    if step.milestone:
        hints.append(MILESTONE_STEP_HINT)
    if step.critical:
        hints.append(CRITICAL_STEP_HINT)
    return tuple(hints)


def milestone_text(outcome: Outcome) -> str:
    """Return what's said when a ticked step reaches a milestone or finishes the quest.

    Such as ``Milestone reached: M0 Groundwork. Its bonus XP is yours.``; empty when
    it finished nothing.
    """
    name = outcome.milestone_name
    if outcome.quest_milestone == "stage":
        return (
            f"Milestone reached: {name}. Its bonus XP is yours."
            if name
            else "Every step done: its bonus XP is yours."
        )
    if outcome.quest_milestone == "quest":
        box = f", and a prize box for {outcome.prize_box}" if outcome.prize_box else ""
        return f"Quest complete: {name}! Its bonus XP is yours{box}."
    return ""


def told(title: str, outcome: Outcome) -> str:
    """Return the line said when a step is ticked: what it earned, and any milestone."""
    said = f"{title}: +{outcome.xp} XP"
    milestone = milestone_text(outcome)
    return f"{said}. {milestone}" if milestone else said


_LINK = re.compile(r"https?://[^\s<>\"']+")
_TRAILING = ".,;:!?)]}’”"


def linked(text: str) -> list[tuple[str, str | None]]:
    """Split ``text`` into pieces, each plain (``None``) or a web address (the address).

    An address ends before trailing punctuation, so "see https://x.org." links
    ``https://x.org``.
    """
    pieces: list[tuple[str, str | None]] = []
    at = 0
    for match in _LINK.finditer(text):
        address = match.group().rstrip(_TRAILING)
        if not address.partition("://")[2]:
            continue
        if match.start() > at:
            pieces.append((text[at : match.start()], None))
        pieces.append((address, address))
        at = match.start() + len(address)
    if at < len(text):
        pieces.append((text[at:], None))
    return pieces
