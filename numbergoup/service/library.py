"""The Library: what its page shows, and keeping the puzzles solved there.

The Library opens once its room is built in the Taproom. The puzzles
themselves are solved in the UI with :class:`numbergoup.games.library.Puzzle`;
a solved one is kept here, up to the day's limit, and its blueprints go to the
Taproom's upgrades (see :class:`~numbergoup.service.taproom.TaproomService`).
"""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from numbergoup.domain.errors import UserError
from numbergoup.domain.skills import Skill
from numbergoup.games import library as rules
from numbergoup.games import taproom
from numbergoup.games.ledger import utc_now
from numbergoup.games.library import Library, Puzzle, Tome
from numbergoup.service.hub import TOPIC_TAPROOM, Hub
from numbergoup.service.progress import ProgressService
from numbergoup.service.taproom import TaproomService
from numbergoup.storage.ledger import LedgerStore

NOT_BUILT = "Build the Library in the Taproom first."
NOT_SOLVED = "That puzzle isn't solved yet."


@dataclass(frozen=True)
class TomeState:
    """A tome, and why it can't be read yet (``None`` if it can)."""

    tome: Tome
    reason: str | None


@dataclass(frozen=True)
class LibraryState:
    """Everything the Library shows at one moment."""

    built: bool
    wits_level: int
    solved_today: int
    daily_solves: int  # how many are kept a day
    blueprints: int  # left to spend on upgrades
    tomes: tuple[TomeState, ...]

    @property
    def practice(self) -> bool:
        """Return whether today's solves are all kept (puzzles now are practice)."""
        return self.solved_today >= self.daily_solves


class LibraryService:
    """The Library's puzzles and blueprints."""

    def __init__(
        self,
        hub: Hub,
        progress: ProgressService,
        taproom_service: TaproomService,
        now: Callable[[], datetime] = utc_now,
    ) -> None:
        """Work with ``hub``'s database; ``now`` supplies the time (UTC)."""
        self._hub = hub
        self._progress = progress
        self._taproom = taproom_service
        self._now = now
        self._store = LedgerStore(hub.database)

    def library(self) -> Library:
        """Return the Library as its ledger makes it."""
        return rules.build(self._store.entries(rules.GAME))

    def built(self) -> bool:
        """Return whether the Library's room has been built."""
        return taproom.Room.LIBRARY in taproom.build(self._store.entries(taproom.GAME)).rooms

    def _wits(self) -> int:
        return self._progress.skills()[Skill.WITS].level

    def _today(self) -> datetime:
        return self._now().astimezone()

    def state(self) -> LibraryState:
        """Return everything the Library shows now."""
        wits = self._wits()
        return LibraryState(
            built=self.built(),
            wits_level=wits,
            solved_today=self.library().solved_on(self._today().date()),
            daily_solves=rules.daily_solves(wits),
            blueprints=self._taproom.blueprints(),
            tomes=tuple(
                TomeState(tome, None if wits >= tome.wits else f"Needs Wits level {tome.wits}.")
                for tome in Tome
            ),
        )

    def new_puzzle(self, tome: Tome, rng: random.Random | None = None) -> Puzzle:
        """Start a puzzle from ``tome`` (``UserError`` if it can't be read yet)."""
        if not self.built():
            raise UserError(NOT_BUILT)
        if self._wits() < tome.wits:
            raise UserError(f"The {tome.label} needs Wits level {tome.wits}.")
        return Puzzle.scrambled(tome, rng)

    def keep(self, puzzle: Puzzle) -> int:
        """Keep a solved puzzle; return its blueprints (``UserError`` if it can't be kept)."""
        if not self.built():
            raise UserError(NOT_BUILT)
        if not puzzle.solved:
            raise UserError(NOT_SOLVED)
        reason = rules.why_not_keep(
            self.library(), puzzle.tome, self._wits(), self._today().date()
        )
        if reason is not None:
            raise UserError(reason)
        data = {"tome": puzzle.tome.key, "moves": puzzle.moves}
        self._store.add(rules.GAME, rules.SOLVE, self._now(), data)
        self._hub.notify(TOPIC_TAPROOM)
        return puzzle.tome.blueprints
