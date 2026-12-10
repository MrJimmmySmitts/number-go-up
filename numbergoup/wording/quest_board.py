"""How the Quest Board reads, on the desktop and the phone alike."""

from __future__ import annotations

from numbergoup.domain.quest_board import QuestState, Stage

TITLE = "Quest Board"
SUBTITLE = "big jobs, step by step"
NO_QUESTS = (
    "No quests yet. Start one with + Quest, or import a quest file (.quest.md), "
    "such as one made from a guide."
)
NO_STEPS = "No steps yet: add the first with + Step."
NEW_STAGE = "Steps"
"""The stage a quest's first step goes in when none is named."""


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
    if state.finished:
        return "Finished!"
    step = state.next_step
    return NO_STEPS if step is None else f"Next: {step.title}"


def stage_text(stage: Stage) -> str:
    """Return a stage's heading with its count, such as ``M0 Advice · 2 / 6``."""
    done = sum(step.done is not None for step in stage.steps)
    return f"{stage.name or NEW_STAGE} · {done} / {len(stage.steps)}"
