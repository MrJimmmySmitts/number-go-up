"""The Adventurers' board: what its page shows, and keeping the trips made from it.

The board is open from the start (a room of the Taproom). Trips are played in
the UI with :class:`numbergoup.games.adventurers.Trip`; a finished one is kept
here, up to the day's limit, with its trophies (for the Taproom's upgrades,
see :class:`~numbergoup.service.taproom.TaproomService`) and its story (for the
chronicle).
"""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from numbergoup.domain.errors import UserError
from numbergoup.domain.skills import Skill
from numbergoup.games import adventurers as rules
from numbergoup.games.adventurers import Board, Destination, Journey, Trip
from numbergoup.games.ledger import utc_now
from numbergoup.service.hub import TOPIC_TAPROOM, Hub
from numbergoup.service.progress import ProgressService
from numbergoup.service.taproom import TaproomService
from numbergoup.storage.ledger import LedgerStore

NOT_OVER = "That trip isn't over yet."


@dataclass(frozen=True)
class DestinationState:
    """A destination, and why a party can't go there yet (``None`` if it can)."""

    destination: Destination
    reason: str | None


@dataclass(frozen=True)
class BoardState:
    """Everything the Adventurers' board shows at one moment."""

    kinship_level: int
    luck: float  # how often a bold choice comes off
    kept_today: int
    daily_trips: int  # how many are kept a day
    trophies: int  # left to spend on upgrades
    destinations: tuple[DestinationState, ...]
    chronicle: tuple[Journey, ...]  # the latest trips kept, newest first

    @property
    def practice(self) -> bool:
        """Return whether today's trips are all kept (trips now are practice)."""
        return self.kept_today >= self.daily_trips


class AdventurersService:
    """The Adventurers' board: its trips, trophies and chronicle."""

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

    def board(self) -> Board:
        """Return the board as its ledger makes it."""
        return rules.build(self._store.entries(rules.GAME))

    def _kinship(self) -> int:
        return self._progress.skills()[Skill.KINSHIP].level

    def _today(self) -> datetime:
        return self._now().astimezone()

    def state(self) -> BoardState:
        """Return everything the board shows now."""
        kinship = self._kinship()
        board = self.board()
        return BoardState(
            kinship_level=kinship,
            luck=rules.luck(kinship),
            kept_today=board.kept_on(self._today().date()),
            daily_trips=rules.daily_trips(kinship),
            trophies=self._taproom.trophies(),
            destinations=tuple(
                DestinationState(
                    destination,
                    None
                    if kinship >= destination.kinship
                    else f"Needs Kinship level {destination.kinship}.",
                )
                for destination in Destination
            ),
            chronicle=board.chronicle(),
        )

    def new_trip(self, destination: Destination, rng: random.Random | None = None) -> Trip:
        """Set out for ``destination`` (``UserError`` if the party can't go there yet)."""
        kinship = self._kinship()
        if kinship < destination.kinship:
            raise UserError(f"{destination.label} needs Kinship level {destination.kinship}.")
        return Trip.start(destination, kinship, rng)

    def keep(self, trip: Trip) -> int:
        """Keep a finished trip; return its trophies (``UserError`` if it can't be kept)."""
        if not trip.done:
            raise UserError(NOT_OVER)
        reason = rules.why_not_keep(
            self.board(), trip.destination, self._kinship(), self._today().date()
        )
        if reason is not None:
            raise UserError(reason)
        data = {
            "destination": trip.destination.key,
            "trophies": trip.trophies,
            "story": list(trip.story),
        }
        self._store.add(rules.GAME, rules.TRIP, self._now(), data)
        self._hub.notify(TOPIC_TAPROOM)
        return trip.trophies
