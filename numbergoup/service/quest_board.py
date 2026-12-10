"""The Quest Board: quests made here or imported from a quest file, and their steps.

Everything typed or read from a file is checked here (see
:mod:`numbergoup.domain.quest_file`). Each change notifies
:data:`~numbergoup.service.hub.TOPIC_QUESTS`; ticking a step off or back also
notifies :data:`~numbergoup.service.hub.TOPIC_TASKS`, as the XP changed.
"""

from __future__ import annotations

from pathlib import Path

from numbergoup.domain.errors import UserError
from numbergoup.domain.progress import Outcome
from numbergoup.domain.quest_board import (
    QuestState,
    clean_details,
    clean_quest_title,
    clean_stage,
    clean_step_title,
    clean_summary,
    order_quests,
)
from numbergoup.domain.quest_file import (
    MAX_FILE_BYTES,
    TOO_BIG,
    QuestFileError,
    QuestPlan,
    plan_of,
    read_quest_file,
    read_quest_text,
    write_quest,
)
from numbergoup.service.hub import TOPIC_QUESTS, TOPIC_TASKS, Hub
from numbergoup.service.progress import ProgressService
from numbergoup.storage.quest_board import QuestStore


class QuestBoardService:
    """Keeps the quests on the Quest Board, and what ticking their steps earns."""

    def __init__(self, hub: Hub, progress: ProgressService) -> None:
        """Work with ``hub``; ``progress`` says what a ticked step earned."""
        self._hub = hub
        self._progress = progress
        self._store = QuestStore(hub.database)

    # ----- reading -----

    def board(self) -> list[QuestState]:
        """Return every quest: those under way first, then new ones, then finished ones."""
        return order_quests(self._store.states())

    def quest(self, quest_id: int) -> QuestState:
        """Return one quest with its steps (``UserError`` if it's gone)."""
        state = self._store.state(quest_id)
        if state is None:
            raise UserError("That quest no longer exists.")
        return state

    def export_text(self, quest_id: int) -> str:
        """Return a quest as a quest file's text, as it stands."""
        return write_quest(plan_of(self.quest(quest_id)))

    # ----- making quests -----

    def _add(self, plan: QuestPlan) -> QuestState:
        quest_id = self._store.insert_quest(plan, self._hub.today())
        self._hub.notify(TOPIC_QUESTS)
        if any(step.done for stage in plan.stages for step in stage.steps):
            self._hub.notify(TOPIC_TASKS)
        return self.quest(quest_id)

    def create(self, title: str, summary: str = "") -> QuestState:
        """Start a new quest with no steps yet."""
        return self._add(QuestPlan(clean_quest_title(title), clean_summary(summary)))

    def import_text(self, text: str) -> QuestState:
        """Add the quest a quest file's ``text`` describes (``QuestFileError`` if it can't)."""
        return self._add(read_quest_text(text))

    def import_file(self, path: Path) -> QuestState:
        """Add the quest in the quest file at ``path`` (``QuestFileError`` if it can't)."""
        try:
            if path.stat().st_size > MAX_FILE_BYTES:
                raise QuestFileError(TOO_BIG)
            with path.open("rb") as file:
                data = file.read(MAX_FILE_BYTES + 1)
        except OSError as error:
            raise QuestFileError(f"That file can't be read ({error.strerror}).") from None
        return self._add(read_quest_file(data))

    def change(self, quest_id: int, title: str, summary: str) -> None:
        """Change a quest's title and what it's for."""
        self.quest(quest_id)
        self._store.update_quest(quest_id, clean_quest_title(title), clean_summary(summary))
        self._hub.notify(TOPIC_QUESTS)

    def delete(self, quest_id: int) -> QuestState:
        """Take a quest and its steps off the board (their XP goes too); return it."""
        state = self.quest(quest_id)
        self._store.delete_quest(state.quest)
        self._hub.notify(TOPIC_QUESTS)
        if state.xp:
            self._hub.notify(TOPIC_TASKS)
        return state

    # ----- steps -----

    def _step_quest(self, step_id: int) -> QuestState:
        quest_id = self._store.quest_of(step_id)
        if quest_id is None:
            raise UserError("That step no longer exists.")
        return self.quest(quest_id)

    def add_step(self, quest_id: int, title: str, details: str = "", stage: str = "") -> None:
        """Add a step at the end of ``stage`` (a new stage goes last)."""
        state = self.quest(quest_id)
        self._store.insert_step(
            state.quest, clean_stage(stage), clean_step_title(title), clean_details(details)
        )
        self._hub.notify(TOPIC_QUESTS)

    def change_step(self, step_id: int, title: str, details: str = "") -> None:
        """Change what a step says."""
        self._step_quest(step_id)
        self._store.update_step(step_id, clean_step_title(title), clean_details(details))
        self._hub.notify(TOPIC_QUESTS)

    def delete_step(self, step_id: int) -> None:
        """Remove a step (and the XP it earned)."""
        state = self._step_quest(step_id)
        self._store.delete_step(step_id)
        self._notify_xp(state.xp, self.quest(state.quest.id).xp)

    def tick(self, step_id: int) -> Outcome:
        """Tick a step off today, and say what it earned (with stage and quest bonuses)."""
        state = self._step_quest(step_id)
        step = next(step for step in state.steps if step.id == step_id)
        if step.done is not None:
            raise UserError("That step is already done.")
        snapshot = self._progress.snapshot()
        self._store.set_done(step_id, self._hub.today())
        earned = self.quest(state.quest.id).xp - state.xp
        outcome = self._progress.outcome(snapshot, earned, 0, None, None)
        self._notify_xp(0, earned)
        return outcome

    def untick(self, step_id: int) -> None:
        """Put a done step back to do, taking back what it earned."""
        state = self._step_quest(step_id)
        self._store.set_done(step_id, None)
        self._notify_xp(state.xp, self.quest(state.quest.id).xp)

    def _notify_xp(self, before: int, after: int) -> None:
        self._hub.notify(TOPIC_QUESTS)
        if before != after:
            self._hub.notify(TOPIC_TASKS)
