"""The Quest Board tab's actions: the quests, and crafting, reshaping and ticking them off.

:class:`QuestLog` is the part of the companion the phone's Quest Board uses, as
the desktop's panel and page can do (quest files are imported on the computer,
and reach the phone by syncing). Each change asks for a sync.
"""

from __future__ import annotations

from datetime import date

from numbergoup.domain.progress import Outcome
from numbergoup.domain.quest_board import QuestState
from numbergoup.domain.quest_craft import Draft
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

    def craft_quest(self, draft: Draft) -> QuestState:
        """Add the quest drafted in Quest Craft."""
        return self._change(lambda book: book.quest_board.craft(draft))

    def recraft_quest(self, quest_id: int, draft: Draft) -> QuestState:
        """Reshape the quest ``quest_id`` to ``draft``."""
        return self._change(lambda book: book.quest_board.recraft(quest_id, draft))

    def add_from_tome(self, key: str) -> QuestState:
        """Add the Quest Tome's quest ``key``."""
        return self._change(lambda book: book.quest_board.add_from_tome(key))

    def delete_quest(self, quest_id: int) -> QuestState:
        """Take a quest and its steps off the board; return it."""
        return self._change(lambda book: book.quest_board.delete(quest_id))

    def add_step(self, quest_id: int, title: str, details: str = "", stage: str = "") -> None:
        """Add a step at the end of the milestone ``stage``."""
        self._change(lambda book: book.quest_board.add_step(quest_id, title, details, stage))

    def change_step(self, step_id: int, title: str, details: str = "") -> None:
        """Change what a step says."""
        self._change(lambda book: book.quest_board.change_step(step_id, title, details))

    def set_step_notes(self, step_id: int, notes: str) -> None:
        """Keep your own notes on a step."""
        self._change(lambda book: book.quest_board.set_notes(step_id, notes))

    def set_stage(
        self,
        quest_id: int,
        stage: str,
        due: date | None,
        track: str = "",
        *,
        critical: bool = False,
    ) -> None:
        """Set a quest's milestone ``stage``'s day to reach it by, track, and if it's critical."""
        self._change(
            lambda book: book.quest_board.set_stage(quest_id, stage, due, track, critical=critical)
        )

    def set_step_marks(self, step_id: int, *, milestone: bool, critical: bool) -> None:
        """Make a step its milestone's step or not, and critical or not."""
        self._change(
            lambda book: book.quest_board.set_marks(
                step_id, milestone=milestone, critical=critical
            )
        )

    def delete_step(self, step_id: int) -> None:
        """Remove a step."""
        self._change(lambda book: book.quest_board.delete_step(step_id))

    def tick_step(self, step_id: int) -> Outcome:
        """Tick a step off today; return what it earned."""
        return self._change(lambda book: book.quest_board.tick(step_id))

    def untick_step(self, step_id: int) -> None:
        """Put a done step back to do."""
        self._change(lambda book: book.quest_board.untick(step_id))
