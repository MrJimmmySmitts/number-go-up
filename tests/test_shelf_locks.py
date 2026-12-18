"""Tests for Minesweeper's cabinet on the shelf: Magical Locks, with the app's records.

The locks' own rules, sizes and drawing are tested in magical-locks; these test
what the app brings to it: the locks won (from every device's records), counted
by size and mode, opening the next size and keeping a size won before open, and
the cabinet's key.
"""

from __future__ import annotations

import os
import sys
import unittest
from datetime import UTC, datetime
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from magicallocks.guided import GuidedLock
from magicallocks.lock import SIZES, Closed, Lock, Size
from magicallocks.modes import Mode
from magicallocks.spec import SPEC as LOCKS_SPEC

from numbergoup.games.arcade.player import Player
from numbergoup.games.arcade.scores import GAME, PLAYED, build, played_data
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.ledger import Entry
from numbergoup.shelf import PHONE_SHELF, SHELF, practice_text
from numbergoup.shelf.bricks import SPEC as BRICKS
from numbergoup.shelf.mines import SPEC, arcanist_of, make

AT = datetime(2026, 12, 8, 9, 0, tzinfo=UTC)


class LocksOnTheShelfTests(unittest.TestCase):
    def test_it_is_minesweepers_cabinet_renamed(self) -> None:
        self.assertIs(SHELF[Cabinet.MINES], SPEC)
        self.assertIs(PHONE_SHELF[Cabinet.MINES], SPEC)
        self.assertEqual((SPEC.key, SPEC.name), ("mines", "Magical Locks"))
        self.assertTrue(SPEC.timed, "its record is still the fastest win")
        self.assertEqual(SPEC.variants[1:], SIZES, "the tutorial, then the sizes")
        self.assertEqual(SPEC.draw, LOCKS_SPEC.draw)
        self.assertEqual(SPEC.touch_help, LOCKS_SPEC.touch_help)

    def test_new_players_start_at_the_tutorial(self) -> None:
        self.assertEqual(SPEC.first_variant(), "tutorial.standard")
        self.assertIsInstance(make(1, "tutorial.standard"), GuidedLock)

    def test_a_lesson_is_practice_and_noted_nowhere(self) -> None:
        said = practice_text(SPEC, "tutorial.standard", won=True)
        self.assertTrue(said, "what the lesson says when it's done")
        self.assertEqual(practice_text(SPEC, "tutorial", won=False), "")
        self.assertIsNone(practice_text(SPEC, "trinket.standard", won=True), "a lock is noted")
        self.assertIsNone(practice_text(BRICKS, "tutorial", won=True), "only the locks' lessons")

    def test_wins_of_the_size_before_open_the_next(self) -> None:
        self.assertIsNone(make(1, "trinket").closed, "the trinket is open to anyone")
        self.assertEqual(make(1, "beginner").closed, Closed(Size.TRINKET, 10))
        player = Player(wins={"trinket.standard": 6, "trinket.zen": 4})
        self.assertEqual(arcanist_of(player).clears, {"trinket.standard": 6, "trinket.zen": 4})
        self.assertIsNone(make(1, "beginner.standard", player).closed)
        self.assertIsNotNone(make(1, "coffer", player).closed)

    def test_a_size_won_in_any_mode_stays_open_in_every_mode(self) -> None:
        player = Player(wins={"vault.zen": 1})
        for variant in ("vault", "vault.standard", "vault.zen"):
            self.assertIsNone(make(1, variant, player).closed, variant)
        door = make(1, "expert", Player(wins={"expert": 1}))
        self.assertIsInstance(door, Lock)
        self.assertEqual((door.size, door.closed), (Size.DOOR, None))
        self.assertIsNotNone(make(1, "reliquary.zen", player).closed)

    def test_the_games_before_modes_are_hardcores(self) -> None:
        self.assertIs(make(1, "expert").mode, Mode.HARDCORE, "an old record's variant")
        self.assertIs(make(1, "expert.standard").mode, Mode.STANDARD)

    def test_the_wins_come_from_the_records(self) -> None:
        def played(order: int, variant: str, *, won: bool) -> Entry:
            data = played_data(Cabinet.MINES, 10, variant, 30.0, won=won)
            return Entry(GAME, PLAYED, AT, data, uid=str(order))

        scores = build([
            played(1, "expert", won=True),
            played(2, "intermediate", won=False),
            played(3, "beginner", won=True),
            played(4, "beginner", won=True),
        ])  # fmt: skip
        self.assertEqual(scores.wins_by_variant(Cabinet.MINES), {"expert": 1, "beginner": 2})
        self.assertEqual(scores.wins_by_variant(Cabinet.SNAKE), {})


if __name__ == "__main__":
    unittest.main()
