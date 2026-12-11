"""How the Quest Board reads, on the desktop and the phone alike."""

from __future__ import annotations

import re

from numbergoup.domain.quest_board import GATE_BONUS, STEP_XP, QuestState, Stage, Step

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
    """Return a stage's heading with its count and settings.

    Such as ``M3 Find the trailer · 2 / 8 · cart · by 1 Feb 2027``, and ``🔒`` first
    while an earlier checkpoint seals it.
    """
    done = sum(step.done is not None for step in stage.steps)
    parts = [f"{stage.name or NEW_STAGE}", f"{done} / {len(stage.steps)}"]
    if stage.track:
        parts.append(stage.track)
    if stage.due:
        parts.append(f"by {stage.due.day} {stage.due:%b %Y}")
    return ("🔒 " if stage.sealed else "") + " · ".join(parts)


CHECKPOINT = "Checkpoint"
MAIN_QUEST = "Main Quest"
SEALED_HINT = "Sealed until the checkpoint before it is cleared."
FINISHED = {
    "checkpoint": "Checkpoint cleared: the next stage is open.",
    "stage": "Chapter complete: its bonus XP is yours.",
    "quest": "Quest complete! Its bonus XP is yours.",
}
"""What's said when ticking a step clears a checkpoint or finishes a stage or the quest."""


def step_xp(step: Step) -> int:
    """Return the XP ticking ``step`` off earns by itself (more for a checkpoint)."""
    return STEP_XP + (GATE_BONUS if step.gate else 0)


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
