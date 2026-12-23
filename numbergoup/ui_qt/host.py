"""What each component may use from the main window.

Components take a small host interface instead of the whole
:class:`~numbergoup.ui_qt.app.MainWindow`; mypy checks the window provides it.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Protocol, TypeVar

if TYPE_CHECKING:
    from datetime import date

    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QWidget
    from sketchkit.palette import Palette

    from numbergoup.domain.categories import Category
    from numbergoup.domain.tasks import TaskState
    from numbergoup.games.cabinets import Cabinet
    from numbergoup.music import MusicPlayer
    from numbergoup.palette import Background, Highlight
    from numbergoup.service.book import Book
    from numbergoup.sound import SoundPlayer
    from numbergoup.square.layout import Layout, PanelKind
    from numbergoup.ui_qt.hold import HoldTarget
    from numbergoup.ui_qt.phone_link import PhoneLink

T = TypeVar("T")


class HasBook(Protocol):
    """The open profile's services."""

    @property
    def book(self) -> Book:
        """The open profile's services."""
        ...


class Coloured(Protocol):
    """The current colours, and a window to parent dialogs on."""

    @property
    def colours(self) -> Palette:
        """The current palette."""
        ...

    def dialog_parent(self) -> QWidget:
        """The window dialogs should sit over."""
        ...


class Sounded(Protocol):
    """Plays the sound effects."""

    @property
    def sounds(self) -> SoundPlayer:
        """The sound effects player."""
        ...


class Feedback(Protocol):
    """Telling the user how things went."""

    def say(self, message: str, *, error: bool = False, seconds: int = 6) -> None:
        """Show ``message`` in the status line for a few seconds."""

    def call(self, operation: Callable[..., T], *args: Any) -> T | None:
        """Run a data operation, reporting problems; ``None`` if it failed."""


class TaskMenus(Protocol):
    """The right-click menu for a task."""

    def task_menu(self, position: QPoint, state: TaskState) -> None:
        """Show the menu for ``state``'s task at the screen point ``position``."""


class Holds(Protocol):
    """Press-and-hold to complete a task."""

    def begin_hold(self, target: HoldTarget) -> None:
        """Start charging ``target``."""

    def end_hold(self, target: HoldTarget, *, quiet: bool = False) -> None:
        """Let go of ``target``: cancel the charge if it was too soon."""


class NewTasks(Protocol):
    """Adding your own task."""

    def new_task(self, title: str = "", category: Category | None = None) -> object:
        """Start adding a task, optionally pre-filled (returns the dialog)."""


class Undo(Protocol):
    """Taking back today's completion of a task."""

    def undo_task(self, task_id: int) -> None:
        """Take back today's completion of a task (and its XP)."""


class TaskMenuHost(HasBook, Coloured, Feedback, Undo, Protocol):
    """What the task menu uses."""


class EditorHost(HasBook, Coloured, Feedback, Protocol):
    """What the journal and notes panels use."""


class JournalDays(Protocol):
    """Opening the journal on a day."""

    def show_journal_day(self, day: date) -> None:
        """Open the journal on ``day``."""


class CalendarVisits(Protocol):
    """Opening the full calendar, and going back from it."""

    def open_calendar(self, day: date | None = None) -> None:
        """Show the full calendar in the panels' place, on ``day`` (today if not given)."""

    def close_calendar(self) -> None:
        """Go back from the full calendar to the Town Square's panels."""


class CalendarHost(HasBook, Coloured, Feedback, CalendarVisits, Protocol):
    """What the Calendar panel uses."""


class CalendarPageHost(HasBook, Coloured, Feedback, JournalDays, CalendarVisits, Protocol):
    """What the full calendar's page uses."""


class QuestBoardVisits(Protocol):
    """Opening a quest's page from the Quest Board, and going back."""

    def open_quest(self, quest_id: int) -> None:
        """Show the quest ``quest_id`` in place of the panels."""

    def close_quest(self) -> None:
        """Go back from a quest's page to the Town Square's panels."""


class QuestBoardHost(HasBook, Coloured, Feedback, QuestBoardVisits, Protocol):
    """What the Quest Board panel uses."""


class QuestPageHost(HasBook, Coloured, Feedback, Sounded, QuestBoardVisits, Protocol):
    """What a quest's page uses: the board, and sounds for what ticking a step earns."""


class MainQuestHost(HasBook, Coloured, Feedback, Sounded, QuestBoardVisits, Protocol):
    """What the Main Quest's strip on the daily board uses: ticking, and opening the quest."""


class BudgetHost(HasBook, Coloured, Feedback, Protocol):
    """What the Coffers panel uses."""


class DialogHost(HasBook, Coloured, Feedback, Protocol):
    """What the new-task dialog uses."""


class RecordsHost(HasBook, Coloured, Undo, Protocol):
    """What the records window uses (it lists today's completions, with undo)."""

    def close_records(self) -> None:
        """The records window has closed."""


class LinkHost(HasBook, Coloured, Feedback, Protocol):
    """What the "Link a phone" window uses."""

    @property
    def phone_link(self) -> PhoneLink:
        """The open profile's link to its phones."""
        ...

    def close_link(self) -> None:
        """The "Link a phone" window has closed."""


class CharacterHost(HasBook, Coloured, Feedback, Protocol):
    """What the character strip uses."""


class SurveyVisits(Protocol):
    """Opening the routine survey, and going back from it."""

    def open_survey(self, key: str | None = None) -> None:
        """Show the routine survey (all of it, or just question ``key``)."""

    def close_survey(self) -> None:
        """Go back from the routine survey to the Town Square's panels."""


class TourOffer(Protocol):
    """Offering the spotlight tour when a new profile's routine survey ends."""

    def offer_tour(self) -> None:
        """Start the tour, if it hasn't run on this computer yet."""


class TourStart(Protocol):
    """Starting the spotlight tour of the Town Square (Settings, Take the tour)."""

    def start_tour(self) -> None:
        """Show the Town Square's panels and tour them."""

    def replay_locks_tour(self) -> None:
        """Open Magical Locks on the tour of its modes (Settings' hidden action)."""


class FreshStartHost(HasBook, Coloured, Feedback, SurveyVisits, Protocol):
    """What starting fresh uses: clearing the tasks, then opening the routine survey."""


class CardHost(Coloured, Feedback, TaskMenus, Holds, Protocol):
    """What a task card uses."""


class SuggestionHost(HasBook, Coloured, Feedback, Sounded, Protocol):
    """What the suggestions once the dailies are done use (``bounty.suggestions``)."""


class BoardHost(CardHost, SuggestionHost, FreshStartHost, NewTasks, MainQuestHost, Undo, Protocol):
    """What the Bounty Board uses.

    It makes cards, adds tasks, opens the survey, can start fresh, shows the Main
    Quest, and takes back what's done today (its Done today's **Undo**).
    """


class FullVersion(Protocol):
    """Offers the full version (the window where a licence key is pasted)."""

    def open_licence(self) -> None:
        """Show the Full version window."""


class MiniHost(
    HasBook,
    Coloured,
    Feedback,
    Sounded,
    Holds,
    Undo,
    CalendarVisits,
    QuestBoardVisits,
    FullVersion,
    Protocol,
):
    """What the mini window, its rows and its pages use."""

    def close_mini(self) -> None:
        """Close the mini window and bring back the full one."""

    def quit_from_mini(self) -> None:
        """Quit the app from the mini window (its close button), as the full window's does."""


class ThemeHost(Coloured, Protocol):
    """What the Theme window uses: the current colours, and changing them."""

    def set_theme(self, background: Background, highlight: Highlight) -> None:
        """Show ``background`` lit by ``highlight``."""


class SettingsHost(HasBook, Coloured, Feedback, Sounded, FullVersion, TourStart, Protocol):
    """What the Settings menu uses (sound, music, theme, phones, the tour, the full version)."""

    @property
    def music(self) -> MusicPlayer:
        """The town theme's player."""
        ...

    @property
    def can_link(self) -> bool:
        """Whether this profile can be linked to a phone."""
        ...

    def open_theme(self) -> None:
        """Show the Theme window."""

    def open_link(self) -> None:
        """Show the "Link a phone" window."""

    def locks_controls_changed(self) -> None:
        """Play Magical Locks, if it's open, with the controls just picked."""

    def lock_profile(self) -> None:
        """Close the profile and show the login, forgetting Remember me on this computer."""


class TitleHost(SettingsHost, Protocol):
    """What the Town Square's title bar uses."""

    @property
    def unlocked(self) -> bool:
        """Whether Unlock Mode is on (panels can be moved and resized)."""
        ...

    def set_unlocked(self, on: bool) -> None:
        """Turn Unlock Mode on or off (off saves the layout)."""

    def reset_layout(self) -> None:
        """Put the panels back where a new profile has them."""

    def add_panel(self, kind: PanelKind) -> None:
        """Put the panel ``kind`` back in the Town Square (in Unlock Mode)."""

    @property
    def layout_shown(self) -> Layout:
        """The Town Square's layout now (which panels are placed)."""
        ...

    def open_records(self) -> None:
        """Show the Records window."""

    def open_mini(self) -> None:
        """Swap to the small always-on-top window."""


class QuestVisits(Protocol):
    """Going into a game from Side Quests."""

    def open_game(self, cabinet: Cabinet) -> None:
        """Show ``cabinet``'s game in place of the Town Square's panels (if it's been built)."""


class QuestsHost(HasBook, Coloured, Feedback, QuestVisits, Protocol):
    """What the Side Quests panel uses."""


class ArcadeHost(HasBook, Coloured, Feedback, Sounded, Protocol):
    """What a game's page uses (a prize box opening plays its sound)."""

    def close_game(self) -> None:
        """Go back from a game to the Town Square's panels."""


class RoutineHost(HasBook, Coloured, Feedback, NewTasks, SurveyVisits, TourOffer, Protocol):
    """What the Add tasks panel and the routine survey's page use."""


class PanelsHost(
    HasBook,
    Coloured,
    Feedback,
    Sounded,
    TaskMenus,
    Holds,
    Undo,
    NewTasks,
    QuestVisits,
    SurveyVisits,
    JournalDays,
    CalendarVisits,
    QuestBoardVisits,
    FullVersion,
    Protocol,
):
    """What The Town Square's panels use between them (each takes its own part of this)."""


class PagesHost(ArcadeHost, RoutineHost, CalendarPageHost, QuestPageHost, Protocol):
    """What the pages shown in the panels' place use between them."""


class CompletionHost(HasBook, Coloured, Feedback, Sounded, Protocol):
    """What completing a held task uses (it logs it, then shows the reward)."""

    def refresh(self, *, animate: bool = True) -> None:
        """Redraw everything that depends on logged tasks and XP."""
