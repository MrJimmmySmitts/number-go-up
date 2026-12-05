"""From one end to the other: a game played on the phone shows up on the computer.

Nothing is faked between the two: the desktop's sync server and discovery
responder run on localhost, the phone pairs with a code and finds them the way
it would on Wi-Fi, a game of Snake is played on the phone's game screen until
it ends, and the phone syncs. The desktop's own book then has the game in its
scores, and a game played on the desktop goes back the other way.
"""

from __future__ import annotations

import os
import sys
import tempfile
import threading
import unittest
from datetime import UTC, date, datetime
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # the tests' helpers
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # the app

try:
    import flet as ft
    from phone_fakes import FakeHost
except ImportError:  # the phone's UI is optional
    ft = None  # type: ignore[assignment]

from checks import add_default_tasks
from sealbox.keys import ScryptCost

from numbergoup.games.cabinets import Cabinet
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.service.replica import BookReplica
from numbergoup.sync.discovery import Responder
from numbergoup.sync.pairing import PairingOffer
from numbergoup.sync.server import SyncServer
from numbergoup.ui_mobile.companion import Companion

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing

TODAY = date(2026, 12, 3)
NOW = datetime(2026, 12, 3, 9, 0, tzinfo=UTC)
PASSWORD = "correct horse battery"  # a test profile's password
QUICK = ScryptCost(n=2**10)
LOCAL = "127.0.0.1"


class Ticks:
    """A shared wall clock that moves on a millisecond every time it's read."""

    def __init__(self) -> None:
        self.millis = 1_800_000_000_000
        self._lock = threading.Lock()

    def __call__(self) -> int:
        with self._lock:
            self.millis += 1
            return self.millis


@unittest.skipIf(ft is None, "Flet isn't installed")
class GameToComputerTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)  # last: after everything is closed
        root = Path(self._dir.name)
        patcher = mock.patch("numbergoup.domain.clock.wall_millis", Ticks())
        patcher.start()
        self.addCleanup(patcher.stop)
        # The computer: a profile, its sync server and the responder that answers "where are you?".
        self.store = ProfileStore(root / "desktop", cost=QUICK)
        self.database, _code = self.store.create("Allo", PASSWORD)
        self.addCleanup(self.database.close)
        self.profile_id = self.store.profiles()[0].id
        self.desktop = Book(self.database, clock=lambda: TODAY)
        add_default_tasks(self.desktop)
        self.synced = threading.Event()
        self.server = SyncServer(
            BookReplica(self.desktop, self.profile_id, "Desktop"),
            host=LOCAL,
            port=0,
            on_synced=lambda _result: self.synced.set(),
        )
        self.server.start()
        self.addCleanup(self.server.stop)
        self.offer: PairingOffer | None = None
        self.responder = Responder(
            self.profile_id, self.server.port, host=LOCAL, port=0,
            pairing=lambda: self.offer is not None and not self.offer.expired,
        )  # fmt: skip
        self.responder.start()
        self.addCleanup(self.responder.stop)
        # The phone, looking for computers on localhost.
        self.phone = Companion(
            root / "phone", name="Pixel", cost=QUICK, clock=lambda: TODAY, now=lambda: NOW,
            targets=(LOCAL,), find_port=self.responder.port, find_seconds=1.0,
        )  # fmt: skip
        self.addCleanup(self.phone.lock)

    def pair(self) -> None:
        """Pair the phone by the code the computer shows, and open the profile."""
        self.offer = self.server.offer_pairing(
            lambda: self.store.link_bundle(self.profile_id, self.database)
        )
        profile = self.phone.pair(self.offer.code)
        self.phone.unlock(profile.id, PASSWORD)

    def sync(self) -> None:
        """Sync the phone with the computer and wait for the computer to finish."""
        self.synced.clear()
        self.phone.sync()
        self.assertTrue(self.synced.wait(10), "the computer never finished")

    def play_snake_into_the_wall(self) -> int:
        """Play Classic Snake on the phone's game screen until it ends; return the score."""
        from numbergoup.games.arcade.variants import CLASSIC
        from numbergoup.ui_mobile.arcade.shelf import SNAKE
        from numbergoup.ui_mobile.views.game_view import GameScreen

        self.phone.set_variant(Cabinet.SNAKE, CLASSIC)  # (the open world has no wall)
        host = FakeHost(self.phone)
        screen = GameScreen(host, SNAKE, seed=1)
        screen.play.width, screen.play.height = 360.0, 360.0
        screen.play.tap(10, 10)  # (sets it off)
        for _ in range(200):
            screen.frame(0.25)
            if screen.play.game.over:
                break
        self.assertTrue(screen.play.game.over, "the snake met the wall")
        self.assertEqual(len(host.toasts), 1, "the end was noted")
        return screen.play.game.score

    def test_a_game_on_the_phone_is_in_the_computers_scores(self) -> None:
        self.pair()
        self.assertEqual(self.desktop.arcade.scores().plays(Cabinet.SNAKE), 0)
        score = self.play_snake_into_the_wall()
        self.sync()
        scores = self.desktop.arcade.scores()
        self.assertEqual(scores.plays(Cabinet.SNAKE), 1, "the phone's game reached the computer")
        self.assertEqual(scores.best(Cabinet.SNAKE), score)

    def test_a_game_on_the_computer_reaches_the_phone(self) -> None:
        self.pair()
        self.desktop.arcade.finish(Cabinet.SNAKE, 42, "", 61.0)
        self.sync()
        self.assertEqual(self.phone.scores().best(Cabinet.SNAKE), 42)
        self.play_snake_into_the_wall()
        self.sync()
        self.assertEqual(self.desktop.arcade.scores().plays(Cabinet.SNAKE), 2, "both games")
        self.assertEqual(self.phone.scores().plays(Cabinet.SNAKE), 2)


if __name__ == "__main__":
    unittest.main()
