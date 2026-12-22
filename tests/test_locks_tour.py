"""When Magical Locks' tour of its modes is due (numbergoup.service.locks_tour)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from checks import present
from sealbox.keys import ScryptCost

from numbergoup.domain.settings import LOCKS_TOUR_SHOWN, is_shared
from numbergoup.games.cabinets import Cabinet
from numbergoup.profiles import ProfileStore
from numbergoup.service.arcade import variant_setting
from numbergoup.service.book import Book
from numbergoup.service.locks_tour import locks_tour


class LocksTourTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        store = ProfileStore(Path(folder.name), cost=ScryptCost(n=2**10))
        database, _ = store.create("Jim", "correct horse")
        self.book = Book(database)
        self.addCleanup(database.close)

    def test_a_new_player_is_shown_it_once(self) -> None:
        self.assertIsNotNone(locks_tour(self.book))
        self.assertIsNone(locks_tour(self.book))

    def test_a_player_who_has_picked_a_lock_is_not(self) -> None:
        self.book.set_setting(variant_setting(Cabinet.MINES), "beginner.standard")
        self.assertIsNone(locks_tour(self.book))

    def test_a_player_who_has_played_on_another_device_is_not(self) -> None:
        self.book.arcade.finish(Cabinet.MINES, 0, "trinket.standard", 60.0, won=True)
        self.assertIsNone(locks_tour(self.book))

    def test_asked_for_it_comes_again(self) -> None:
        locks_tour(self.book)
        self.assertIsNotNone(locks_tour(self.book, asked=True))

    def test_only_a_player_going_on_to_the_tutorial_is_told_so(self) -> None:
        new = present(locks_tour(self.book)).stops[-1].stop.text
        self.book.set_setting(variant_setting(Cabinet.MINES), "beginner.standard")
        back = present(locks_tour(self.book, asked=True)).stops[-1].stop.text
        self.assertIn("Tutorial", new)
        self.assertNotIn("Tutorial", back)

    def test_it_is_noted_on_this_device_only(self) -> None:
        self.assertFalse(is_shared(LOCKS_TOUR_SHOWN))


if __name__ == "__main__":
    unittest.main()
