"""Importing a quest file or HTML guide, and exporting a quest (Qt).

The file windows, then the service.

What's read is checked by the service (see :mod:`numbergoup.domain.quest_file`);
a refusal is said in the status line.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtWidgets import QFileDialog

from numbergoup.domain.quest_file import file_name

if TYPE_CHECKING:
    from numbergoup.domain.quest_board import QuestState
    from numbergoup.ui_qt.host import QuestBoardHost

FILTERS = "Quest files (*.quest.md *.md *.txt);;All files (*)"
IMPORT_FILTERS = (
    "Quest files and guides (*.quest.md *.md *.txt *.html *.htm);;"
    "Quest files (*.quest.md *.md *.txt);;HTML guides (*.html *.htm);;All files (*)"
)


def import_quest(host: QuestBoardHost, path: Path | None = None) -> QuestState | None:
    """Ask for a quest file (unless ``path`` is given), add its quest, and say so."""
    if path is None:
        chosen, _filter = QFileDialog.getOpenFileName(
            host.dialog_parent(), "Import a quest or a guide", "", IMPORT_FILTERS
        )
        if not chosen:
            return None
        path = Path(chosen)
    state = host.call(host.book.quest_board.import_file, path)
    if state is not None:
        host.say(f"Added the quest “{state.quest.title}” ({state.total} steps).")
    return state


def export_quest(host: QuestBoardHost, state: QuestState, path: Path | None = None) -> bool:
    """Ask where (unless ``path`` is given), and save the quest there as a quest file."""
    if path is None:
        chosen, _filter = QFileDialog.getSaveFileName(
            host.dialog_parent(), "Export the quest", file_name(state.quest.title), FILTERS
        )
        if not chosen:
            return False
        path = Path(chosen)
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
