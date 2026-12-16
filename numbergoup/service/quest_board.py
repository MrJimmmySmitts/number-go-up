"""The Quest Board: quests crafted here, from the Quest Tome or a quest file, and their steps.

Everything typed or read from a file is checked here (see
:mod:`numbergoup.domain.quest_file`). Each change notifies
:data:`~numbergoup.service.hub.TOPIC_QUESTS`; ticking a step off or back also
notifies :data:`~numbergoup.service.hub.TOPIC_TASKS`, as the XP changed.

A step ticked off (or imported done) is claimed for its quest first
(:mod:`numbergoup.domain.quest_claims`), so another copy of the same quest pays
nothing for it, its bonuses or its prize box.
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
    clean_stage,
    clean_step_title,
    finishing,
    lock,
    order_quests,
)
from numbergoup.domain.quest_claims import Claim, step_key
from numbergoup.domain.quest_craft import Draft, checked, plan_of_draft, settings_of
from numbergoup.domain.quest_file import (
    MAX_FILE_BYTES,
    TOO_BIG,
    QuestFileError,
    QuestPlan,
    plan_of,
    read_quest_file,
    write_quest,
)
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
        state = self.quest(quest_id)
        self._claim(state, [step.id for step in state.steps if step.done is not None])
        self._hub.notify(TOPIC_QUESTS)
        if any(step.done for stage in plan.stages for step in stage.steps):
            self._hub.notify(TOPIC_TASKS)
        return self.quest(quest_id)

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

    def craft(self, draft: Draft) -> QuestState:
        """Add the quest drafted in Quest Craft (``UserError`` if it can't be one)."""
        return self._add(plan_of_draft(checked(draft)))

    def recraft(self, quest_id: int, draft: Draft) -> QuestState:
        """Reshape the quest ``quest_id`` to ``draft``, all at once, and return it.

        Its steps in the draft (by id) keep what's ticked, their details and notes;
        the rest are deleted, with the XP they earned. A step in the draft whose id
        is gone (deleted on another device meanwhile) is added as a new one.
        """
        state = self.quest(quest_id)
        tidy = checked(draft)
        rows = [(step.id, "", step.title) for step in tidy.loose]
        rows += [(step.id, m.name, step.title) for m in tidy.milestones for step in m.steps]
        self._store.reshape(state.quest, tidy.goal, tidy.summary, settings_of(tidy), rows)
        after = self.quest(quest_id)
        self._notify_xp(state.xp, after.xp)
        return after

    def add_from_tome(self, key: str) -> QuestState:
        """Add the Quest Tome's quest ``key`` (see :mod:`numbergoup.quest_tome`)."""
        plan = from_tome(key)
        if plan is None:
            raise UserError("That quest isn't in the Quest Tome.")
        return self._add(copy.deepcopy(plan))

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
        """Add a step at the end of the milestone ``stage`` (a new one goes last)."""
        state = self.quest(quest_id)
        self._store.insert_step(
            state.quest, clean_stage(stage), clean_step_title(title), clean_details(details)
        )
        self._notify_xp(state.xp, self.quest(quest_id).xp)

    def change_step(self, step_id: int, title: str, details: str = "") -> None:
        """Change what a step says."""
        self._step_quest(step_id)
        self._store.update_step(step_id, clean_step_title(title), clean_details(details))
        self._hub.notify(TOPIC_QUESTS)

    def set_notes(self, step_id: int, notes: str) -> None:
        """Keep your own notes on a step."""
        self._step_quest(step_id)
        self._store.set_notes(step_id, clean_notes(notes))
        self._hub.notify(TOPIC_QUESTS)

    def set_stage(
        self,
        quest_id: int,
        stage: str,
        due: date | None,
        track: str = "",
        *,
        critical: bool = False,
    ) -> None:
        """Set a quest's milestone ``stage``'s day to reach it by, track, and if it's critical.

        A ``critical`` one holds back the milestones after it on its track until it's reached.
        """
        state = self.quest(quest_id)
        if not any(found.name == stage for found in state.stages):
            raise UserError("That milestone no longer exists.")
        if critical and not stage:
            raise UserError("Only a milestone with a name can be critical.")
        setting = StageSetting(due, clean_track(track), critical)
        self._store.set_stage(state.quest, stage, setting)
        self._hub.notify(TOPIC_QUESTS)

    def set_marks(self, step_id: int, *, milestone: bool, critical: bool) -> None:
        """Mark a step as its stage's milestone step or not, and as critical or not.

        A milestone step is locked until the rest of its stage is done, a ``critical``
        one until the steps above it are.
        """
        self._step_quest(step_id)
        self._store.set_marks(step_id, milestone=milestone, critical=critical)
        self._hub.notify(TOPIC_QUESTS)

    def delete_step(self, step_id: int) -> None:
        """Remove a step (and the XP it earned)."""
        state = self._step_quest(step_id)
        self._store.delete_step(step_id)
        self._notify_xp(state.xp, self.quest(state.quest.id).xp)

    def tick(self, step_id: int) -> Outcome:
        """Tick a step off today, and say what it earned (with milestone and quest bonuses)."""
        state = self._step_quest(step_id)
        step = next(step for step in state.steps if step.id == step_id)
        if step.done is not None:
            raise UserError("That step is already done.")
        if (found := lock(state, step_id)) is not None:
            raise UserError(found.text)
        finishes = finishing(state, step_id)
        snapshot = self._progress.snapshot()
        self._claim(state, [step_id])
        self._store.set_done(step_id, self._hub.today())
        after = self.quest(state.quest.id)
        earned = after.xp - state.xp
        outcome = self._progress.outcome(snapshot, earned, 0, None, None)
        name = state.quest.title if finishes == "quest" else step.stage
        box = None
        if finishes == "quest" and self._prizes is not None and after.pays_bonus:
            box = self._prizes.earn_quest_box(state.quest.uid)
        self._notify_xp(0, earned)
        return replace(
            outcome,
            quest_milestone=finishes,
            milestone_name=name if finishes else "",
            prize_box=box.label if box is not None else "",
        )

    def _claim(self, state: QuestState, step_ids: list[int]) -> None:
        """Claim the steps ``step_ids`` of ``state`` that no quest has claimed yet.

        Each goes to the quest that ticked the same step off first, if another (from
        before claims were kept) has it done; else to ``state``'s quest.
        """
        owned = self._store.owners()
        others = [other for other in self._store.states() if other.quest.uid != state.quest.uid]
        for step in state.steps:
            key = step_key(state.quest.title, step.stage, step.title)
            if step.id not in step_ids or key in owned:
                continue
            earlier = [
                (found.done, other.quest.id, other.quest.uid)
                for other in others
                for found in other.steps
                if found.done is not None
                and step_key(other.quest.title, found.stage, found.title) == key
            ]
            owned[key] = min(earlier)[2] if earlier else state.quest.uid
            self._store.claim(Claim(key, owned[key]))

    def untick(self, step_id: int) -> None:
        """Put a done step back to do, taking back what it earned."""
        state = self._step_quest(step_id)
        self._store.set_done(step_id, None)
        self._notify_xp(state.xp, self.quest(state.quest.id).xp)

    def _notify_xp(self, before: int, after: int) -> None:
        self._hub.notify(TOPIC_QUESTS)
        if before != after:
            self._hub.notify(TOPIC_TASKS)
