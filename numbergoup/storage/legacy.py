"""Data from the app's earlier name, Daybook: its database and JSON file."""

from __future__ import annotations

import contextlib
import json
import os
import sqlite3
from collections.abc import Iterable
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, Any

from numbergoup.domain.constants import (
    LEGACY_DATABASE_NAME,
    LEGACY_FOLDER_NAME,
    LEGACY_JSON_NAME,
    MAX_LEGACY_IMPORT_BYTES,
)
from numbergoup.domain.skills import DEFAULT_SKILL, skills_to_text, suggest_skills
from numbergoup.domain.text import now_text
from numbergoup.storage.files import platform_data_dir
from numbergoup.storage.upgrade import categorise, ensure_journal_task

if TYPE_CHECKING:
    from numbergoup.storage.database import Database


def legacy_database_paths() -> list[Path]:
    """Return where the app kept its database when it was called Daybook."""
    paths = []
    override = os.environ.get("DAYBOOK_DATA_DIR")
    if override:
        paths.append(Path(override) / LEGACY_DATABASE_NAME)
    paths.append(platform_data_dir(LEGACY_FOLDER_NAME) / LEGACY_DATABASE_NAME)
    return paths


def adopt_legacy_database(path: Path, candidates: Iterable[Path]) -> Path | None:
    """Copy an old Daybook database to ``path`` if there is no database there yet.

    The original is left untouched. Returns the file that was copied, if any.
    """
    if path.exists():
        return None
    for candidate in candidates:
        if candidate.is_file():
            path.parent.mkdir(parents=True, exist_ok=True)
            source = sqlite3.connect(f"file:{candidate}?mode=ro", uri=True)
            target = sqlite3.connect(path)
            try:
                source.backup(target)
            finally:
                target.close()
                source.close()
            return candidate
    return None


def _records(raw: dict[str, Any], key: str) -> list[dict[str, Any]]:
    """Return the records listed under ``key``, skipping anything that isn't one."""
    listed = raw.get(key)
    if not isinstance(listed, list):
        return []
    return [item for item in listed if isinstance(item, dict)]


def import_legacy_json(database: Database, json_path: Path) -> None:
    """Bring in data saved by the JSON-based version of Daybook."""
    if not json_path.is_file() or json_path.stat().st_size > MAX_LEGACY_IMPORT_BYTES:
        return
    try:
        raw = json.loads(json_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if not isinstance(raw, dict):
        return
    stamp = now_text()
    positions: dict[str, float] = {}
    rarity = {"high": "rare", "medium": "uncommon", "low": "common"}
    settings = raw.get("settings")
    with database.transaction() as connection:
        for item in _records(raw, "entries"):
            text = " ".join(str(item.get("text", "")).split())
            if not text or item.get("status") == "migrated":
                continue
            day = str(item.get("day", ""))
            with contextlib.suppress(ValueError):
                date.fromisoformat(day)
                positions[day] = positions.get(day, 0.0) + 1
                connection.execute(
                    "INSERT INTO journal_entries"
                    " (entry_date, position, text, created_at, updated_at)"
                    " VALUES (?, ?, ?, ?, ?)",
                    (day, positions[day], text, stamp, stamp),
                )
        for item in _records(raw, "tasks"):
            title = " ".join(str(item.get("title", "")).split())
            if title and item.get("status") != "done":
                connection.execute(
                    "INSERT INTO tasks (title, rarity, skills, created_at) VALUES (?, ?, ?, ?)",
                    (
                        title,
                        rarity.get(str(item.get("priority")), "common"),
                        skills_to_text(suggest_skills(title) or (DEFAULT_SKILL,)),
                        stamp,
                    ),
                )
        for key, value in (settings if isinstance(settings, dict) else {}).items():
            connection.execute(
                "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                (str(key), json.dumps(value)),
            )
        connection.execute(
            "DELETE FROM logs WHERE task_id IN (SELECT id FROM tasks WHERE kind = 'journal')"
        )
        connection.execute("DELETE FROM tasks WHERE kind = 'journal'")
        ensure_journal_task(connection)
        connection.execute("UPDATE tasks SET starred = 1 WHERE category = 'other'")
        categorise(connection)
    with contextlib.suppress(OSError):
        json_path.replace(json_path.with_name(LEGACY_JSON_NAME + ".imported"))
    database.notice = "Your earlier data was imported into the new database."
