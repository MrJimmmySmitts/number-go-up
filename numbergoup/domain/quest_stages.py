"""A quest's stages' own settings: the day to reach each one by, its track, and if it's critical.

A stage is only a name its steps share, so what's set on a stage is kept with the
quest, by name: ``{"M3 Find the trailer": {"due": "2027-02-01", "track": "cart",
"critical": true}}``.
The quest carries it as text (it syncs with the quest), so it is read here as data
from outside: anything that isn't a stage's setting of the right shape and size is
left out, never trusted.

A track ("cart", "it") groups stages that run side by side, to colour and filter
them. It is a short word of lower-case letters, digits and hyphens. A critical
milestone must be reached before the ones after it on its track open.
"""

from __future__ import annotations

import contextlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date

from numbergoup.domain.errors import UserError

MAX_TRACK = 20
MAX_STAGES_TEXT = 20_000
"""The most text a quest's stage settings may take (the database refuses more)."""

_TRACK = re.compile(r"[a-z0-9][a-z0-9-]*")


@dataclass(frozen=True)
class StageSetting:
    """What's set on one stage: the day to reach it by, its track, and if it's critical."""

    due: date | None = None
    track: str = ""
    critical: bool = False
    """Whether the milestones after it on its track wait until it's reached."""

    @property
    def empty(self) -> bool:
        """Return whether nothing is set."""
        return self.due is None and not self.track and not self.critical


def clean_track(text: str) -> str:
    """Tidy a track's name to a short lower-case word; empty for none (``UserError`` if bad)."""
    track = "-".join(text.strip().lower().split())
    if not track:
        return ""
    if len(track) > MAX_TRACK or not _TRACK.fullmatch(track):
        raise UserError(
            f"A track is one short word of letters, digits and hyphens (at most {MAX_TRACK})."
        )
    return track


def _setting(raw: object) -> StageSetting | None:
    if not isinstance(raw, dict):
        return None
    due: date | None = None
    if isinstance(raw.get("due"), str):
        with contextlib.suppress(ValueError):
            due = date.fromisoformat(raw["due"])
    track = ""
    if isinstance(raw.get("track"), str):
        with contextlib.suppress(UserError):
            track = clean_track(raw["track"])
    setting = StageSetting(due, track, raw.get("critical") is True)
    return None if setting.empty else setting


def read_settings(text: object) -> dict[str, StageSetting]:
    """Return the stage settings stored as ``text``, leaving out anything not right."""
    if not isinstance(text, str) or len(text) > MAX_STAGES_TEXT:
        return {}
    try:
        raw = json.loads(text)
    except ValueError:
        return {}
    if not isinstance(raw, dict):
        return {}
    found = {}
    for name, value in raw.items():
        setting = _setting(value)
        if isinstance(name, str) and setting is not None:
            found[name] = setting
    return found


def write_settings(settings: Mapping[str, StageSetting]) -> str:
    """Return ``settings`` as the text to store (settings with nothing set are left out).

    Raises:
        UserError: There are too many to store.
    """
    raw = {
        name: {
            key: value
            for key, value in (
                ("due", setting.due.isoformat() if setting.due else ""),
                ("track", setting.track),
                ("critical", setting.critical),
            )
            if value
        }
        for name, setting in sorted(settings.items())
        if not setting.empty
    }
    text = json.dumps(raw, ensure_ascii=False, separators=(",", ":"))
    if len(text) > MAX_STAGES_TEXT:
        raise UserError("That quest has too many stage settings to keep.")
    return text
