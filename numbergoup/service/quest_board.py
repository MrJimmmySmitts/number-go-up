"""The Quest Board: quests made here or imported from a quest file, and their steps.

Everything typed or read from a file is checked here (see
:mod:`numbergoup.domain.quest_file`). Each change notifies
:data:`~numbergoup.service.hub.TOPIC_QUESTS`; ticking a step off or back also
notifies :data:`~numbergoup.service.hub.TOPIC_TASKS`, as the XP changed.
"""

from __future__ import annotations

import copy
from dataclasses import replace
from datetime import date
from pathlib import Path

from numbergoup.domain.errors import UserError
from numbergoup.domain.progress import Outcome
from numbergoup.domain.quest_board import (
    QuestState,
    clean_details,
    clean_notes,
    clean_quest_title,
    clean_stage,
    clean_step_title,
    clean_summary,
    finishing,
    order_quests,
    sealing,
)
from numbergoup.domain.quest_file import (
    MAX_FILE_BYTES,
    TOO_BIG,
    QuestFileError,
    QuestPlan,
    plan_of,
    read_quest_file,
    write_quest,
)
from numbergoup.domain.quest_forge import Answers, forge
from numbergoup.domain.quest_guide import GUIDE_SUFFIXES, MAX_GUIDE_BYTES, read_guide
from numbergoup.domain.quest_stages import StageSetting, clean_track
from numbergoup.domain.settings import MAIN_QUEST
from numbergoup.quest_tome import from_tome
from numbergoup.service.hub import TOPIC_QUESTS, TOPIC_TASKS, Hub
from numbergoup.service.prizes import PrizeService
from numbergoup.service.progress import ProgressService
from numbergoup.storage.quest_board import QuestStore


class QuestBoardService:
    """Keeps the quests on the Quest Board, and what ticking their steps earns."""

    def __init__(
        self, hub: Hub, progress: ProgressService, prizes: PrizeService | None = None
    ) -> None:
        """Work with ``hub``; ``progress`` says what a ticked step earned.

        Finishing a quest earns a prize box from ``prizes``, if given.
        """
        self._hub = hub
        self._progress = progress
        self._prizes = prizes
        self._store = QuestStore(hub.database)

    # ----- reading -----

    def board(self) -> list[QuestState]:
        """Return every quest: the Main Quest, those under way, new ones, then finished ones."""
        ordered = order_quests(self._store.states())
        main = self._main_uid()
        return sorted(ordered, key=lambda state: state.quest.uid != main)

    # ----- the Main Quest -----

    def _main_uid(self) -> str:
        stored = self._hub.setting(MAIN_QUEST, "")
        return stored if isinstance(stored, str) else ""  # synced: anything else is ignored

    def main(self) -> QuestState | None:
        """Return the Main Quest, whose next step shows on the daily board, if one's picked.

        A finished or deleted quest is no longer the Main Quest.
        """
        uid = self._main_uid()
        if not uid:
            return None
        found = next((s for s in self._store.states() if s.quest.uid == uid), None)
        return None if found is None or found.finished else found

    def is_main(self, quest_id: int) -> bool:
        """Return whether the quest ``quest_id`` is the Main Quest."""
        main = self.main()
        return main is not None and main.quest.id == quest_id

    def set_main(self, quest_id: int | None) -> bool:
        """Make the quest ``quest_id`` the Main Quest (``None``: no Main Quest).

        Returns whether there's a Main Quest now (a finished quest can't be one).
        """
        state = None if quest_id is None else self.quest(quest_id)
        if state is not None and state.finished:
            raise UserError("That quest is finished: pick one still under way.")
        self._hub.set_setting(MAIN_QUEST, "" if state is None else state.quest.uid)
        self._hub.notify(TOPIC_QUESTS)
        return state is not None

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

    def import_file(self, path: Path) -> QuestState:
        """Add the quest in the file at ``path`` (``QuestFileError`` if it can't).

        An ``.html`` guide is read for its quest (see
        :mod:`numbergoup.domain.quest_guide`); anything else as a quest file.
        """
        guide = path.suffix.lower() in GUIDE_SUFFIXES
        limit = MAX_GUIDE_BYTES if guide else MAX_FILE_BYTES
        try:
            if path.stat().st_size > limit:
                raise QuestFileError("That guide is too big to read." if guide else TOO_BIG)
            with path.open("rb") as file:
                data = file.read(limit + 1)
        except OSError as error:
            raise QuestFileError(f"That file can't be read ({error.strerror}).") from None
        return self._add(read_guide(data) if guide else read_quest_file(data))

    def preview(self, answers: Answers) -> QuestPlan:
        """Return the plan the Quest Forge makes from ``answers`` today, without adding it."""
        return forge(answers, self._hub.today())

    def forge(self, answers: Answers) -> QuestState:
        """Add the quest the Quest Forge makes from ``answers``."""
        return self._add(self.preview(answers))

    def add_from_tome(self, key: str) -> QuestState:
        """Add the Quest Tome's quest ``key`` (see :mod:`numbergoup.quest_tome`)."""
        plan = from_tome(key)
        if plan is None:
            raise UserError("That quest isn't in the Quest Tome.")
        return self._add(copy.deepcopy(plan))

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

    def add_step(
        self, quest_id: int, title: str, details: str = "", stage: str = "", gate: bool = False
    ) -> None:
        """Add a step at the end of ``stage`` (a new stage goes last), a checkpoint if ``gate``."""
        state = self.quest(quest_id)
        self._store.insert_step(
            state.quest, clean_stage(stage), clean_step_title(title), clean_details(details), gate
        )
        self._hub.notify(TOPIC_QUESTS)

    def change_step(
        self, step_id: int, title: str, details: str = "", gate: bool | None = None
    ) -> None:
        """Change what a step says, and whether it's a checkpoint (unchanged if ``None``)."""
        state = self._step_quest(step_id)
        step = next(step for step in state.steps if step.id == step_id)
        self._store.update_step(
            step_id,
            clean_step_title(title),
            clean_details(details),
            step.gate if gate is None else gate,
        )
        self._notify_xp(state.xp, self.quest(state.quest.id).xp)

    def set_notes(self, step_id: int, notes: str) -> None:
        """Keep your own notes on a step."""
        self._step_quest(step_id)
        self._store.set_notes(step_id, clean_notes(notes))
        self._hub.notify(TOPIC_QUESTS)

    def set_stage(self, quest_id: int, stage: str, due: date | None, track: str = "") -> None:
        """Set the day a quest's ``stage`` is to be reached by, and its track."""
        state = self.quest(quest_id)
        if not any(found.name == stage for found in state.stages):
            raise UserError("That stage no longer exists.")
        self._store.set_stage(state.quest, stage, StageSetting(due, clean_track(track)))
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
        if (gate := sealing(state, step_id)) is not None:
            raise UserError(f"Sealed: clear the checkpoint “{gate.title}” first.")
        finishes = finishing(state, step_id)
        snapshot = self._progress.snapshot()
        self._store.set_done(step_id, self._hub.today())
        earned = self.quest(state.quest.id).xp - state.xp
        outcome = self._progress.outcome(snapshot, earned, 0, None, None)
        milestone = finishes or ("checkpoint" if step.gate else None)
        name = state.quest.title if finishes == "quest" else step.stage
        box = None
        if finishes == "quest" and self._prizes is not None:
            box = self._prizes.earn_quest_box(state.quest.uid)
        self._notify_xp(0, earned)
        return replace(
            outcome,
            quest_milestone=milestone,
            milestone_name=name if milestone else "",
            prize_box=box.label if box is not None else "",
        )

    def untick(self, step_id: int) -> None:
        """Put a done step back to do, taking back what it earned."""
        state = self._step_quest(step_id)
        self._store.set_done(step_id, None)
        self._notify_xp(state.xp, self.quest(state.quest.id).xp)

    def _notify_xp(self, before: int, after: int) -> None:
        self._hub.notify(TOPIC_QUESTS)
        if before != after:
            self._hub.notify(TOPIC_TASKS)
