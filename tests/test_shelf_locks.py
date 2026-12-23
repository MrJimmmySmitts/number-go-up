"""Tests for Minesweeper's cabinet on the shelf: Magical Locks, with the app's records.

The locks' own rules, sizes and drawing are tested in magical-locks; these test
what the app brings to it: the cabinet's key, every size open, what's only
practice, and the controls picked in the app's settings.
"""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from arcadeshell.play import Play
from magicallocks.guided import GuidedLock
from magicallocks.hourglass import Run
from magicallocks.lock import SIZES, Size
from magicallocks.modes import Mode
from magicallocks.spec import SPEC as LOCKS_SPEC

from numbergoup.games.cabinets import Cabinet
from numbergoup.shelf import PHONE_SHELF, SHELF, practice_text
from numbergoup.shelf.bricks import SPEC as BRICKS
from numbergoup.shelf.locks_controls import LocksControls, controls_named, played_with
from numbergoup.shelf.mines import SPEC, VAULT, make, opens_next


class LocksOnTheShelfTests(unittest.TestCase):
    def test_it_is_minesweepers_cabinet_renamed(self) -> None:
        self.assertIs(SHELF[Cabinet.MINES], SPEC)
        self.assertIs(PHONE_SHELF[Cabinet.MINES], SPEC)
        self.assertEqual((SPEC.key, SPEC.name), ("mines", "Magical Locks"))
        self.assertTrue(SPEC.timed, "its record is still the fastest win")
        keys = [key for key, _name in SPEC.variants]
        lessons = ["tutorial", "vault-tutorial", "hourglass-tutorial"]
        self.assertEqual(keys[:3], lessons, "a tutorial for each mode")
        self.assertEqual(SPEC.variants[3:-1], SIZES, "then the sizes")
        self.assertEqual(keys[-1], "hourglass")
        self.assertTrue(SPEC.lists_groups, "its modes are picked by the play here")
        self.assertEqual(SPEC.draw, LOCKS_SPEC.draw)
        self.assertEqual(SPEC.touch_help, LOCKS_SPEC.touch_help)

    def test_new_players_start_at_the_tutorial(self) -> None:
        self.assertEqual(SPEC.first_variant(), "tutorial.standard")
        self.assertIsInstance(make(1, "tutorial.standard"), GuidedLock)

    def test_a_lesson_is_practice_and_noted_nowhere(self) -> None:
        for key in ("tutorial", "vault-tutorial", "hourglass-tutorial"):
            with self.subTest(key):
                lesson = make(1, f"{key}.standard")
                self.assertEqual(practice_text(SPEC, key, lesson), "")
                lesson.won = True
                said = practice_text(SPEC, f"{key}.standard", lesson)
                self.assertTrue(said, "what the lesson says when it's done")
        lesson = make(1, "tutorial.standard")
        lock = make(1, "trinket.standard")
        self.assertIsNone(practice_text(SPEC, "trinket.standard", lock), "a lock is noted")
        self.assertIsNone(practice_text(BRICKS, "tutorial", lesson), "only the locks' lessons")

    def test_a_run_of_the_hourglass_is_noted_nowhere_yet(self) -> None:
        run = make(1, "hourglass.standard")
        run.end()
        said = practice_text(SPEC, "hourglass.standard", run)
        self.assertEqual(said, "Out of sand · 0 sectors · level 1.")

    def test_a_run_offers_its_upgrades_and_charms_through_the_app(self) -> None:
        play = Play(SPEC, 7, "hourglass.standard")
        run = play.game
        assert isinstance(run, Run)
        self.assertEqual(len(play.tools()), 3, "a button for each charm")
        for left, top in ((100, 100), (110, 100)):  # the middle sector, and the one beside it
            run.point(left + 5.5, top + 5.5)
            for x in range(left, left + 10):
                for y in range(top, top + 10):
                    if (x, y) not in run.traps:
                        run.dissipate((x, y))
        offer = play.offer()
        assert offer is not None
        self.assertEqual(len(offer.choices), 3)
        play.tick(1 / 60)
        play.tick(1.0)
        self.assertTrue(play.choose(offer.choices[0].key))
        self.assertIsNone(play.offer())

    def test_after_a_lesson_it_opens_at_the_last_pick_or_the_vault(self) -> None:
        self.assertEqual(VAULT, "ancients.standard")
        self.assertEqual(SPEC.variant_or_first(VAULT), VAULT, "one of its own")
        self.assertEqual(opens_next("expert.zen", ""), "expert.zen", "a size is come back to")
        self.assertEqual(opens_next("tutorial.standard", ""), VAULT)
        self.assertEqual(opens_next("vault-tutorial.zen", "tutorial.standard"), VAULT)
        self.assertEqual(opens_next("tutorial.standard", "expert.zen"), "expert.zen")

    def test_every_size_is_open_from_the_start(self) -> None:
        for size in Size:
            if size is not Size.ANCIENTS:
                with self.subTest(size.key):
                    self.assertIs(make(1, size.key).size, size)

    def test_the_games_before_modes_are_hardcores(self) -> None:
        self.assertIs(make(1, "expert").mode, Mode.HARDCORE, "an old record's variant")
        self.assertIs(make(1, "expert.standard").mode, Mode.STANDARD)

    def test_the_controls_are_standard_until_hold_to_open_is_picked(self) -> None:
        self.assertIs(controls_named(""), LocksControls.STANDARD)
        for hostile in ({"hold": 1}, ["hold"], 7, "hold'; DROP TABLE settings", None):
            self.assertIs(controls_named(hostile), LocksControls.STANDARD)
        self.assertIs(controls_named("hold"), LocksControls.HOLD)
        self.assertFalse(played_with(SPEC, LocksControls.STANDARD).tap_flags, "a click opens")
        hold = played_with(SPEC, LocksControls.HOLD)
        self.assertTrue(hold.tap_flags, "a click seals")
        self.assertEqual((hold.key, hold.make), (SPEC.key, make), "still the app's")
        self.assertIs(played_with(BRICKS, LocksControls.HOLD), BRICKS, "no other game's")

    def test_each_choice_says_what_it_does_on_each_device(self) -> None:
        both = (False, True)
        said = {(way, touch): way.hint(touch=touch) for way in LocksControls for touch in both}
        self.assertEqual(said, {
            (LocksControls.STANDARD, False): "Click to open a stone, right-click to seal a trap",
            (LocksControls.STANDARD, True): "Tap to open a stone, press and hold to seal a trap",
            (LocksControls.HOLD, False): "Press and hold to open a stone, click to seal a trap",
            (LocksControls.HOLD, True): "Press and hold to open a stone, tap to seal a trap",
        })  # fmt: skip


if __name__ == "__main__":
    unittest.main()
