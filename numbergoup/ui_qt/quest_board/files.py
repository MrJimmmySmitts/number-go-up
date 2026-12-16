"""Importing a quest file or HTML guide, and exporting a quest (Qt).

The file windows, then the service.

The windows open in the folder last used for a quest file, on this device (a setting
that doesn't sync); the first time, in ``Documents/Number Go Up/Quests``, made then, so
quest files have a home to be found in.

What's read is checked by the service (see :mod:`numbergoup.domain.quest_file`);
a refusal is said in the status line.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QStandardPaths
from PySide6.QtWidgets import QFileDialog

from numbergoup.domain.quest_file import file_name

if TYPE_CHECKING:
    from numbergoup.domain.quest_board import QuestState
    from numbergoup.ui_qt.host import QuestBoardHost

FOLDER_SETTING = "quests.folder"
"""The folder a quest file was last imported from or exported to (this device's)."""
QUESTS_FOLDER = ("Number Go Up", "Quests")
"""Where quest files live until another folder is used, inside Documents."""

FILTERS = "Quest files (*.quest.md *.md *.txt);;All files (*)"
IMPORT_FILTERS = (
    "Quest files and guides (*.quest.md *.md *.txt *.html *.htm);;"
    "Quest files (*.quest.md *.md *.txt);;HTML guides (*.html *.htm);;All files (*)"
)


def documents() -> Path:
    """Return this user's Documents folder (their home folder if the system has none)."""
    found = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
    return Path(found) if found else Path.home()


def start_folder(host: QuestBoardHost) -> Path:
    """Return the folder a file window opens in: the last one used, or the Quests folder."""
    saved = host.book.setting(FOLDER_SETTING, "")
    if isinstance(saved, str) and saved and Path(saved).is_dir():
        return Path(saved)
    folder = documents().joinpath(*QUESTS_FOLDER)
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError:  # a read-only or missing Documents: the window still opens
        return documents()
    return folder


def _used(host: QuestBoardHost, path: Path) -> None:
    """Remember ``path``'s folder for the next file window."""
    host.call(host.book.set_setting, FOLDER_SETTING, str(path.parent))


def import_quest(host: QuestBoardHost, path: Path | None = None) -> QuestState | None:
    """Ask for a quest file (unless ``path`` is given), add its quest, and say so."""
    if path is None:
        chosen, _filter = QFileDialog.getOpenFileName(
            host.dialog_parent(),
            "Import a quest or a guide",
            str(start_folder(host)),
            IMPORT_FILTERS,
        )
        if not chosen:
            return None
        path = Path(chosen)
        _used(host, path)
    state = host.call(host.book.quest_board.import_file, path)
    if state is not None:
        host.say(f"Added the quest “{state.quest.title}” ({state.total} steps).")
    return state


def export_quest(host: QuestBoardHost, state: QuestState, path: Path | None = None) -> bool:
    """Ask where (unless ``path`` is given), and save the quest there as a quest file."""
    if path is None:
        suggested = start_folder(host) / file_name(state.quest.title)
        chosen, _filter = QFileDialog.getSaveFileName(
            host.dialog_parent(), "Export the quest", str(suggested), FILTERS
        )
        if not chosen:
            return False
        path = Path(chosen)
        _used(host, path)
    text = host.call(host.book.quest_board.export_text, state.quest.id)
    if text is None:
        return False
    try:
        path.write_text(text, encoding="utf-8")
    except OSError as error:
        host.say(f"The quest couldn't be saved there ({error.strerror}).", error=True)
        return False
    host.say(f"Saved the quest as {path.name}.")
    return True
