"""Tests for Minesweeper's cabinet on the shelf: Magical Locks, with the app's level and records.

The locks' own rules, levels and drawing are tested in magical-locks; these test
what the app brings to it: the character's level as the arcanist's, the sizes
won before (from every device's records) staying open, and the cabinet's key.
"""

from __future__ import annotations

import os
import sys
import unittest
from datetime import UTC, datetime
from pathlib import Path
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from magicallocks import levels
from magicallocks.levels import OPENS
from magicallocks.lock import SIZES, Lock, Size
from magicallocks.modes import Mode
from magicallocks.spec import SPEC as LOCKS_SPEC

from numbergoup.games.arcade.player import Player
from numbergoup.games.arcade.scores import GAME, PLAYED, build, played_data
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.ledger import Entry
from numbergoup.shelf import PHONE_SHELF, SHELF
from numbergoup.shelf.mines import SPEC, arcanist_of, make

AT = datetime(2026, 12, 8, 9, 0, tzinfo=UTC)


class LocksOnTheShelfTests(unittest.TestCase):
    def test_it_is_minesweepers_cabinet_renamed(self) -> None:
        self.assertIs(SHELF[Cabinet.MINES], SPEC)
        self.assertIs(PHONE_SHELF[Cabinet.MINES], SPEC)
        self.assertEqual((SPEC.key, SPEC.name), ("mines", "Magical Locks"))
        self.assertTrue(SPEC.timed, "its record is still the fastest win")
        self.assertEqual(SPEC.variants, SIZES)
        self.assertEqual(SPEC.draw, LOCKS_SPEC.draw)
        self.assertIn("character's level", SPEC.touch_help[-1])

    def test_every_size_opens_while_the_locks_are_tried_out(self) -> None:
        self.assertTrue(levels.ALL_OPEN, "Magical Locks' switch, for testing")
        for key, _name in SIZES:
            self.assertIsNone(make(1, key).closed_until, key)

    @mock.patch.object(levels, "ALL_OPEN", False)
    def test_the_characters_level_is_the_arcanists(self) -> None:
        self.assertIsNone(make(1, "beginner").closed_until, "the padlock is open to anyone")
        chest = make(1, "intermediate", Player(level=OPENS[Size.CHEST] - 1))
        self.assertEqual(chest.closed_until, OPENS[Size.CHEST])
        self.assertIsNone(make(1, "intermediate", Player(level=OPENS[Size.CHEST])).closed_until)

    def test_a_size_won_before_stays_open(self) -> None:
        player = Player(level=1, won=frozenset({"expert"}))
        self.assertEqual(arcanist_of(player).opened, frozenset({"expert"}))
        door = make(1, "expert", player)
        self.assertIsInstance(door, Lock)
        self.assertEqual((door.size, door.closed_until), (Size.DOOR, None))

    @mock.patch.object(levels, "ALL_OPEN", False)
    def test_a_size_won_in_any_mode_stays_open_in_every_mode(self) -> None:
        player = Player(level=1, won=frozenset({"vault.zen"}))
        for variant in ("vault", "vault.standard", "vault.zen"):
            self.assertIsNone(make(1, variant, player).closed_until, variant)
        self.assertIsNotNone(make(1, "sanctum.zen", player).closed_until)

    def test_the_games_before_modes_are_hardcores(self) -> None:
        self.assertIs(make(1, "expert").mode, Mode.HARDCORE, "an old record's variant")
        self.assertIs(make(1, "expert.standard").mode, Mode.STANDARD)
        self.assertEqual(SPEC.first_variant(), "beginner.standard", "new players: Standard")

    def test_the_sizes_won_come_from_the_records(self) -> None:
        def played(order: int, variant: str, *, won: bool) -> Entry:
            data = played_data(Cabinet.MINES, 10, variant, 30.0, won=won)
            return Entry(GAME, PLAYED, AT, data, uid=str(order))

        scores = build([
            played(1, "expert", won=True),
            played(2, "intermediate", won=False),
            played(3, "beginner", won=True),
        ])  # fmt: skip
        self.assertEqual(scores.won_variants(Cabinet.MINES), frozenset({"expert", "beginner"}))
        self.assertEqual(scores.won_variants(Cabinet.SNAKE), frozenset())


if __name__ == "__main__":
    unittest.main()
