"""The Quest Board's quests and their steps.

A step names its quest by the quest's uid (the same on every device), so a quest
and its steps sync as separate rows and still find each other. Steps whose quest
is gone (deleted on another device before they arrived) are left out. A step's
``gate`` column (once a checkpoint) says it's a milestone step.
"""

from __future__ import annotations

import sqlite3
from datetime import UTC, date, datetime
from typing import TYPE_CHECKING

from numbergoup.domain.quest_board import Quest, QuestState, Step, group_steps
from numbergoup.domain.quest_claims import CLAIM, GAME, Claim, owners, step_key
from numbergoup.domain.quest_stages import StageSetting, read_settings, write_settings
from numbergoup.domain.text import now_text
from numbergoup.storage.ledger import LedgerStore

if TYPE_CHECKING:
    from collections.abc import Mapping

    from numbergoup.domain.quest_file import QuestPlan
    from numbergoup.storage.database import Database


def _quest_from_row(row: sqlite3.Row) -> Quest:
    return Quest(
        id=row["id"],
        uid=row["uid"],
        title=row["title"],
        summary=row["summary"],
        settings=read_settings(row["stages"]),
    )


def _step_from_row(row: sqlite3.Row) -> Step:
    return Step(
        id=row["id"],
        stage=row["stage"],
        position=row["position"],
        title=row["title"],
        details=row["details"],
        done=date.fromisoformat(row["done"]) if row["done"] else None,
        notes=row["notes"],
        milestone=bool(row["gate"]),
        critical=bool(row["critical"]),
    )


class QuestStore:
    """The Quest Board's quests and steps."""

    def __init__(self, database: Database) -> None:
        """Work with ``database``."""
        self._db = database
        self._ledger = LedgerStore(database)

    # ----- reading -----

    def owners(self) -> dict[str, str]:
        """Return the quest (by uid) each claimed step belongs to, by the step's key."""
        entries = sorted(
            (entry for entry in self._ledger.entries(GAME) if entry.action == CLAIM),
            key=lambda entry: entry.order,
        )
        claims = (Claim.from_data(entry.data) for entry in entries)
        return owners(claim for claim in claims if claim is not None)

    def claim(self, claim: Claim) -> None:
        """Keep ``claim`` (the first one for its key is the one that counts)."""
        self._ledger.add(GAME, CLAIM, datetime.now(UTC), claim.data())

    @staticmethod
    def _state(quest: Quest, steps: list[Step], owned: Mapping[str, str]) -> QuestState:
        """Return ``quest`` with its ``steps``, the ones other quests ``owned`` unpaid."""
        unpaid = frozenset(
            step.id
            for step in steps
            if step.done is not None
            and owned.get(step_key(quest.title, step.stage, step.title), quest.uid) != quest.uid
        )
        return QuestState(quest, group_steps(steps, quest.settings), unpaid)

    def states(self) -> list[QuestState]:
        """Return every quest with its steps, in the order they were made."""
        connection = self._db.connection
        steps: dict[str, list[Step]] = {}
        for row in connection.execute("SELECT * FROM quest_steps ORDER BY position, id"):
            steps.setdefault(row["quest"], []).append(_step_from_row(row))
        owned = self.owners()
        return [
            self._state(quest, steps.get(quest.uid, []), owned)
            for quest in map(
                _quest_from_row, connection.execute("SELECT * FROM board_quests ORDER BY id")
            )
        ]

    def state(self, quest_id: int) -> QuestState | None:
        """Return one quest with its steps, or ``None``."""
        connection = self._db.connection
        row = connection.execute("SELECT * FROM board_quests WHERE id = ?", (quest_id,)).fetchone()
        if row is None:
            return None
        quest = _quest_from_row(row)
        rows = connection.execute(
            "SELECT * FROM quest_steps WHERE quest = ? ORDER BY position, id", (quest.uid,)
        )
        steps = [_step_from_row(step) for step in rows]
        return self._state(quest, steps, self.owners())

    def quest_of(self, step_id: int) -> int | None:
        """Return the id of the quest a step belongs to (``None`` if either is gone)."""
        row = self._db.connection.execute(
            "SELECT q.id FROM quest_steps s JOIN board_quests q ON q.uid = s.quest WHERE s.id = ?",
            (step_id,),
        ).fetchone()
        return None if row is None else int(row[0])

    def _stage_end(self, quest: Quest, stage: str) -> float:
        """Return a position just after ``stage``'s last step (or the quest's, for a new one)."""
        connection = self._db.connection
        row = connection.execute(
            "SELECT max(position) FROM quest_steps WHERE quest = ? AND stage = ?",
            (quest.uid, stage),
        ).fetchone()
        if row[0] is None:  # a new stage goes last
            row = connection.execute(
                "SELECT max(position) FROM quest_steps WHERE quest = ?", (quest.uid,)
            ).fetchone()
            return 1.0 if row[0] is None else float(row[0]) + 1.0
        last = float(row[0])
        after = connection.execute(
            "SELECT min(position) FROM quest_steps WHERE quest = ? AND position > ?",
            (quest.uid, last),
        ).fetchone()[0]
        return last + 1.0 if after is None else (last + float(after)) / 2

    # ----- writing -----

    def insert_quest(self, plan: QuestPlan, today: date) -> int:
        """Store a quest and its steps (those ticked in ``plan`` done ``today``); return its id."""
        stamp = now_text()
        with self._db.transaction() as connection:
            settings = {stage.name: stage.setting for stage in plan.stages}
            cursor = connection.execute(
                "INSERT INTO board_quests (title, summary, stages, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (plan.title, plan.summary, write_settings(settings), stamp, stamp),
            )
            quest_id = int(cursor.lastrowid or 0)
            uid = connection.execute(
                "SELECT uid FROM board_quests WHERE id = ?", (quest_id,)
            ).fetchone()
            rows = [
                (uid[0], stage.name, float(position), step.title, step.details,
                 today.isoformat() if step.done else "", step.notes, int(step.milestone),
                 int(step.critical), stamp, stamp)
                for position, (stage, step) in enumerate(
                    ((stage, step) for stage in plan.stages for step in stage.steps), start=1
                )
            ]  # fmt: skip
            connection.executemany(
                "INSERT INTO quest_steps (quest, stage, position, title, details, done,"
                " notes, gate, critical, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                rows,
            )
        return quest_id

    def set_stage(self, quest: Quest, stage: str, setting: StageSetting) -> None:
        """Set what ``stage`` of ``quest`` is due by and its track."""
        settings: Mapping[str, StageSetting] = {**quest.settings, stage: setting}
        with self._db.transaction() as connection:
            connection.execute(
                "UPDATE board_quests SET stages = ?, updated_at = ? WHERE id = ?",
                (write_settings(settings), now_text(), quest.id),
            )

    def delete_quest(self, quest: Quest) -> None:
        """Remove a quest and its steps."""
        with self._db.transaction() as connection:
            connection.execute("DELETE FROM quest_steps WHERE quest = ?", (quest.uid,))
            connection.execute("DELETE FROM board_quests WHERE id = ?", (quest.id,))

    def insert_step(self, quest: Quest, stage: str, title: str, details: str) -> None:
        """Add a step at the end of ``stage`` (a new stage goes last)."""
        stamp = now_text()
        position = self._stage_end(quest, stage)
        with self._db.transaction() as connection:
            connection.execute(
                "INSERT INTO quest_steps (quest, stage, position, title, details,"
                " created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (quest.uid, stage, position, title, details, stamp, stamp),
            )

    def update_step(self, step_id: int, title: str, details: str) -> None:
        """Change what a step says."""
        with self._db.transaction() as connection:
            connection.execute(
                "UPDATE quest_steps SET title = ?, details = ?, updated_at = ? WHERE id = ?",
                (title, details, now_text(), step_id),
            )

    def reshape(
        self,
        quest: Quest,
        title: str,
        summary: str,
        settings: Mapping[str, StageSetting],
        steps: list[tuple[int | None, str, str]],
    ) -> None:
        """Make ``quest`` its new title, summary, stage settings and ``steps``, all at once.

        ``steps`` are ``(id, stage, title)`` in order: a step of the quest's (by id)
        keeps its details, notes and whether it's done; one with no id, or an id
        that isn't the quest's, is new. The quest's other steps are deleted.
        """
        stamp = now_text()
        with self._db.transaction() as connection:
            connection.execute(
                "UPDATE board_quests SET title = ?, summary = ?, stages = ?, updated_at = ?"
                " WHERE id = ?",
                (title, summary, write_settings(settings), stamp, quest.id),
            )
            owned = {
                int(row[0])
                for row in connection.execute(
                    "SELECT id FROM quest_steps WHERE quest = ?", (quest.uid,)
                )
            }
            kept = {step_id for step_id, _stage, _title in steps if step_id in owned}
            connection.executemany(
                "DELETE FROM quest_steps WHERE id = ?", [(gone,) for gone in owned - kept]
            )
            for position, (step_id, stage, step_title) in enumerate(steps, start=1):
                if step_id in kept:
                    connection.execute(
                        "UPDATE quest_steps SET stage = ?, position = ?, title = ?,"
                        " updated_at = ? WHERE id = ?",
                        (stage, float(position), step_title, stamp, step_id),
                    )
                else:
                    connection.execute(
                        "INSERT INTO quest_steps (quest, stage, position, title,"
                        " created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                        (quest.uid, stage, float(position), step_title, stamp, stamp),
                    )

    def set_notes(self, step_id: int, notes: str) -> None:
        """Keep your own ``notes`` on a step."""
        with self._db.transaction() as connection:
            connection.execute(
                "UPDATE quest_steps SET notes = ?, updated_at = ? WHERE id = ?",
                (notes, now_text(), step_id),
            )

    def set_marks(self, step_id: int, *, milestone: bool, critical: bool) -> None:
        """Make a step its stage's milestone step or not, and critical or not."""
        with self._db.transaction() as connection:
            connection.execute(
                "UPDATE quest_steps SET gate = ?, critical = ?, updated_at = ? WHERE id = ?",
                (int(milestone), int(critical), now_text(), step_id),
            )

    def set_done(self, step_id: int, day: date | None) -> None:
        """Tick a step off on ``day``, or un-tick it (``None``)."""
        with self._db.transaction() as connection:
            connection.execute(
                "UPDATE quest_steps SET done = ?, updated_at = ? WHERE id = ?",
                (day.isoformat() if day else "", now_text(), step_id),
            )

    def delete_step(self, step_id: int) -> None:
        """Remove a step."""
        with self._db.transaction() as connection:
            connection.execute("DELETE FROM quest_steps WHERE id = ?", (step_id,))
