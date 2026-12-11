"""Sound packs: every effect in another voice, won by levelling up."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import UTC, date, datetime
from pathlib import Path
from typing import TYPE_CHECKING
from unittest import mock

from checks import present

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sealbox.keys import ScryptCost

from numbergoup import sound
from numbergoup.domain.progress import Outcome
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.pocket.today import TodayTask
from numbergoup.pocket.words import outcome_text
from numbergoup.service.book import Book
from numbergoup.sound import SILENT_ENV, SoundPlayer
from numbergoup.sound.effects import build, completion, is_effect
from numbergoup.sound.packs import (
    PACK_SETTING,
    Pack,
    pack_named,
    split_name,
    usable,
    voiced,
    voiced_name,
    won,
    won_at,
    won_text,
)
from numbergoup.storage.database import Database
from numbergoup.ui_mobile.companion import Companion

try:
    from PySide6.QtWidgets import QApplication
except ImportError:  # pragma: no cover - PySide6 is optional for these tests
    QApplication = None  # type: ignore[assignment,misc]
else:
    from qt_fakes import qt_app

if TYPE_CHECKING:
    from numbergoup.ui_qt.app import MainWindow

THURSDAY = datetime(2026, 12, 10, 9, tzinfo=UTC)
TODAY = date(2026, 12, 10)
HOSTILE = ("", None, 3, "ARCANE", "arcane ", "'; DROP TABLE settings; --", "x" * 10_000)


def level_up(book: Book, level: int) -> None:
    """Finish legendary tasks until the character is at ``level`` or more."""
    count = 0
    while book.progress.character().level < level:
        task = book.tasks.add(f"Feat {count}", Rarity.LEGENDARY, [Skill.STRENGTH])
        book.tasks.log(task.id)
        count += 1


class Recorder:
    """A :class:`~numbergoup.sound.SoundOutput` that remembers what it was asked to play."""

    def __init__(self) -> None:
        self.played: list[Path] = []

    def play(self, path: Path) -> None:
        self.played.append(path)

    def stop(self) -> None:
        """Nothing to stop."""


class PackRuleTests(unittest.TestCase):
    def test_packs_are_won_at_levels_1_5_10_and_15(self) -> None:
        self.assertEqual(won(1), [Pack.TAVERN])
        self.assertEqual(won(4), [Pack.TAVERN])
        self.assertEqual(won(5), [Pack.TAVERN, Pack.ARCANE])
        self.assertEqual(won(15), list(Pack))
        self.assertIs(won_at(10), Pack.FORGE)
        self.assertIsNone(won_at(1), "Tavern is had from the start, not won")
        self.assertIsNone(won_at(6))
        self.assertIn("Chiptune", won_text(15))
        self.assertEqual(won_text(7), "")

    def test_a_stored_pack_that_isnt_one_or_isnt_won_is_tavern(self) -> None:
        self.assertIs(pack_named("forge"), Pack.FORGE)
        for hostile in HOSTILE:
            self.assertIs(pack_named(hostile), Pack.TAVERN)
            self.assertIs(usable(hostile, 99), Pack.TAVERN)
        self.assertIs(usable("forge", 9), Pack.TAVERN, "not won yet")
        self.assertIs(usable("forge", 10), Pack.FORGE)

    def test_names_carry_the_pack_and_refuse_strange_ones(self) -> None:
        self.assertEqual(voiced_name("complete", Pack.TAVERN), "complete")
        self.assertEqual(voiced_name("complete", Pack.ARCANE), "complete@arcane")
        self.assertEqual(split_name("complete@forge"), ("complete", Pack.FORGE))
        self.assertEqual(split_name("complete"), ("complete", Pack.TAVERN))
        for hostile in ("complete@tavern", "complete@", "complete@nope", "complete@arcane@x"):
            self.assertIsNone(split_name(hostile), hostile)
            self.assertFalse(is_effect(hostile), hostile)
        self.assertTrue(is_effect(completion(Rarity.EPIC, 3, critical=True) + "@chiptune"))
        self.assertFalse(is_effect("../../secrets@arcane"))
        with self.assertRaises(KeyError):
            build("level_up@nope")

    def test_each_pack_changes_the_sound_and_keeps_it_playable(self) -> None:
        plain = build("complete")
        for pack in (Pack.ARCANE, Pack.FORGE, Pack.CHIPTUNE):
            samples = build(voiced_name("complete", pack))
            self.assertNotEqual(samples, plain, pack)
            self.assertGreaterEqual(len(samples), len(plain), "nothing cut short")
            self.assertTrue(any(samples), pack)
        crushed = build("complete@chiptune")
        self.assertLessEqual(len({round(value, 6) for value in crushed}), 15, "a few steps only")
        self.assertEqual(voiced([], Pack.CHIPTUNE), [])
        self.assertEqual(voiced([0.0, 0.5], Pack.TAVERN), [0.0, 0.5])

    def test_the_phone_says_when_a_pack_is_won(self) -> None:
        item = TodayTask(1, "Run", Rarity.RARE, 40, 3, False, (Skill.DEXTERITY,))
        levelled = Outcome(15, 0, 0, 5, [], rarity=Rarity.RARE)
        self.assertIn("New sound pack: Arcane", outcome_text(item, levelled))
        plain = Outcome(15, 0, 0, 6, [], rarity=Rarity.RARE)
        self.assertNotIn("sound pack", outcome_text(item, plain))


class PlayerPackTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.output = Recorder()
        self.player = SoundPlayer(Path(self._dir.name), output=self.output)

    def test_the_player_plays_each_effect_in_its_pack(self) -> None:
        with mock.patch.dict(os.environ, {SILENT_ENV: ""}):
            self.player.play("complete")
            self.player.pack = Pack.FORGE
            self.player.play("complete")
            self.player.reward(Outcome(15, 0, 0, None, [], rarity=Rarity.RARE), THURSDAY)
        names = [path.stem for path in self.output.played]
        self.assertEqual(names[0], f"complete-v{sound.SOUND_VERSION}")
        self.assertEqual(names[1], f"complete@forge-v{sound.SOUND_VERSION}")
        self.assertTrue(names[2].endswith(f"@forge-v{sound.SOUND_VERSION}"), names[2])


class CompanionPackTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.companion = Companion(
            Path(self._dir.name), cost=ScryptCost(n=2**10), clock=lambda: TODAY
        )
        self.addCleanup(self.companion.lock)
        self.companion.create("Allo", "correct horse")

    def test_a_long_press_steps_through_the_packs_won(self) -> None:
        self.assertIs(self.companion.sound_pack(), Pack.TAVERN)
        self.assertIs(self.companion.next_sound_pack(), Pack.TAVERN, "only Tavern so far")
        level_up(present(self.companion._book), 5)
        self.assertIs(self.companion.next_sound_pack(), Pack.ARCANE)
        self.assertIs(self.companion.sound_pack(), Pack.ARCANE)
        self.assertIs(self.companion.next_sound_pack(), Pack.TAVERN, "round again")

    def test_a_hostile_stored_pack_plays_as_tavern(self) -> None:
        book = present(self.companion._book)
        for hostile in ("forge", "'; DROP TABLE settings; --"):
            book.set_setting(PACK_SETTING, hostile)
            self.assertIs(self.companion.sound_pack(), Pack.TAVERN, hostile)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class PackMenuTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.book = Book(Database(Path(self._dir.name) / "book.db"), clock=lambda: TODAY)
        self.addCleanup(self.book.close)

    def window(self) -> MainWindow:
        from numbergoup.ui_qt.app import MainWindow

        window = MainWindow(self.book)
        self.addCleanup(window.close)
        return window

    def test_locked_packs_wait_for_their_level_and_the_choice_is_kept(self) -> None:
        window = self.window()
        menu = present(window.title_bar).settings.pack
        menu.refresh()
        self.assertTrue(menu.actions[Pack.TAVERN].isChecked())
        self.assertFalse(menu.actions[Pack.ARCANE].isEnabled())
        self.assertIn("level 5", menu.actions[Pack.ARCANE].text())
        self.assertTrue(menu.actions[Pack.ARCANE].toolTip())
        level_up(self.book, 5)
        menu.refresh()
        self.assertTrue(menu.actions[Pack.ARCANE].isEnabled())
        self.assertFalse(menu.actions[Pack.FORGE].isEnabled())
        menu.choose(Pack.ARCANE)
        self.assertIs(window.sounds.pack, Pack.ARCANE)
        self.assertEqual(self.book.setting(PACK_SETTING, None), "arcane")
        window.close()  # closes the book too
        self.book = Book(Database(Path(self._dir.name) / "book.db"), clock=lambda: TODAY)
        self.addCleanup(self.book.close)
        self.assertIs(self.window().sounds.pack, Pack.ARCANE, "read at start")

    def test_a_pack_not_won_is_not_played_even_if_stored(self) -> None:
        self.book.set_setting(PACK_SETTING, "chiptune")
        self.assertIs(self.window().sounds.pack, Pack.TAVERN)


if __name__ == "__main__":
    unittest.main()
