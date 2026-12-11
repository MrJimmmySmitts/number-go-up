"""The Quest Board tab's actions: the quests, and starting, changing and ticking them off.

:class:`QuestLog` is the part of the companion the phone's Quest Board uses, as
the desktop's panel and page can do (quest files are imported on the computer,
and reach the phone by syncing). Each change asks for a sync.
"""

from __future__ import annotations

from datetime import date

from numbergoup.domain.progress import Outcome
from numbergoup.domain.quest_board import QuestState
from numbergoup.domain.quest_forge import Answers
from numbergoup.licensing import Feature
from numbergoup.service.book import Book
from numbergoup.ui_mobile.companion_parts.open_profile import OpenProfile


class QuestLog(OpenProfile):
    """The companion's Quest Board actions (a part of it)."""

    def quests(self) -> list[QuestState]:
        """Return every quest: those under way first, then new ones, then finished ones."""
        return self._with_book(lambda book: book.quest_board.board())

    def quest(self, quest_id: int) -> QuestState:
        """Return one quest with its steps (``UserError`` if it's gone)."""
        return self._with_book(lambda book: book.quest_board.quest(quest_id))

    def main_quest(self) -> QuestState | None:
        """Return the Main Quest (its next step goes on the board), if picked and unlocked."""

        def found(book: Book) -> QuestState | None:
            unlocked = book.licence.has(Feature.QUEST_BOARD)
            return book.quest_board.main() if unlocked else None

        return self._with_book(found)

    def set_main_quest(self, quest_id: int | None) -> None:
        """Make the quest ``quest_id`` the Main Quest (``None``: no Main Quest)."""
        self._change(lambda book: book.quest_board.set_main(quest_id))

    def forge_quest(self, answers: Answers) -> QuestState:
        """Add the quest the Quest Forge makes from ``answers``."""
        return self._change(lambda book: book.quest_board.forge(answers))

    def add_from_tome(self, key: str) -> QuestState:
        """Add the Quest Tome's quest ``key``."""
        return self._change(lambda book: book.quest_board.add_from_tome(key))

    def new_quest(self, title: str, summary: str = "") -> QuestState:
        """Start a quest with no steps yet."""
        return self._change(lambda book: book.quest_board.create(title, summary))

    def change_quest(self, quest_id: int, title: str, summary: str) -> None:
        """Change a quest's title and what it's for."""
        self._change(lambda book: book.quest_board.change(quest_id, title, summary))

    def delete_quest(self, quest_id: int) -> QuestState:
        """Take a quest and its steps off the board; return it."""
        return self._change(lambda book: book.quest_board.delete(quest_id))

    def add_step(
        self, quest_id: int, title: str, details: str = "", stage: str = "", gate: bool = False
    ) -> None:
        """Add a step at the end of ``stage``, a checkpoint if ``gate``."""
        self._change(lambda book: book.quest_board.add_step(quest_id, title, details, stage, gate))

    def change_step(
        self, step_id: int, title: str, details: str = "", gate: bool | None = None
    ) -> None:
        """Change what a step says, and whether it's a checkpoint (unchanged if ``None``)."""
        self._change(lambda book: book.quest_board.change_step(step_id, title, details, gate))

    def set_step_notes(self, step_id: int, notes: str) -> None:
        """Keep your own notes on a step."""
        self._change(lambda book: book.quest_board.set_notes(step_id, notes))

    def set_stage(self, quest_id: int, stage: str, due: date | None, track: str = "") -> None:
        """Set the day a quest's ``stage`` is to be reached by, and its track."""
        self._change(lambda book: book.quest_board.set_stage(quest_id, stage, due, track))

    def delete_step(self, step_id: int) -> None:
        """Remove a step."""
        self._change(lambda book: book.quest_board.delete_step(step_id))

    def tick_step(self, step_id: int) -> Outcome:
        """Tick a step off today; return what it earned."""
        return self._change(lambda book: book.quest_board.tick(step_id))

    def untick_step(self, step_id: int) -> None:
        """Put a done step back to do."""
        self._change(lambda book: book.quest_board.untick(step_id))
