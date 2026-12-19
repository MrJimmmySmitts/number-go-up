"""The app's name, where it keeps data, and size limits."""

from __future__ import annotations

APP_NAME = "Number Go Up"


DATA_FOLDER_NAME = "NumberGoUp"


DATABASE_NAME = "numbergoup.db"


LEGACY_DATABASE_NAME = "daybook.db"


LEGACY_FOLDER_NAME = "Daybook"


LEGACY_JSON_NAME = "daybook.json"


BACKUPS_KEPT = 7


MAX_TITLE_LENGTH = 200


MAX_BULLET_LENGTH = 10_000
"""The longest a note's or the journal's bullet can be: a few pages, room for a long
thought, and a bound on what's pasted in or synced from another device."""


MAX_NOTE_BULLETS = 500


MAX_BULLET_LEVEL = 3
"""How far a note's or the journal's bullet can be indented under the top bullets (four
levels in all)."""


MAX_LEGACY_IMPORT_BYTES = 20 * 1024 * 1024
