"""Tests for the sound player: picking files, quieter copies, and the desktop's outputs."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
import wave
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest import mock

from checks import present

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup import sound
from numbergoup.domain.combo import COMBO_WINDOW, Combo
from numbergoup.domain.progress import Outcome
from numbergoup.domain.rarity import Rarity
from numbergoup.sound import SILENT_ENV, DesktopOutput, SoundPlayer
from numbergoup.sound.effects import COMBO_STEPS, build, completion, is_effect, reward_sound

AT = datetime(2026, 12, 11, 9, 0, tzinfo=UTC)


def outcome(rarity: Rarity | None = Rarity.RARE, **flags: Any) -> Outcome:
    fields: dict[str, Any] = {"character_level_up": None, **flags}
    return Outcome(xp=10, coin=6, bonus_percent=0, new_records=[], rarity=rarity, **fields)


class Recorder:
    """A :class:`~numbergoup.sound.SoundOutput` that remembers what it was asked to play."""

    def __init__(self) -> None:
        self.played: list[Path] = []
        self.stops = 0

    def play(self, path: Path) -> None:
        self.played.append(path)

    def stop(self) -> None:
        self.stops += 1


def loudness(path: Path) -> int:
    with wave.open(str(path)) as stream:
        frames = stream.readframes(stream.getnframes())
    return max(
        abs(int.from_bytes(frames[i : i + 2], "little", signed=True))
        for i in range(0, len(frames), 2)
    )


class PlayerTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.folder = Path(self._dir.name) / "sounds"
        self.output = Recorder()
        self.player = SoundPlayer(self.folder, output=self.output)
        loud = mock.patch.dict(os.environ)
        loud.start()
        self.addCleanup(loud.stop)
        os.environ.pop(SILENT_ENV, None)

    def test_plays_the_full_volume_file(self) -> None:
        self.player.play("complete")
        self.assertEqual(
            self.output.played, [self.folder / f"complete-v{sound.SOUND_VERSION}.wav"]
        )

    def test_quieter_volumes_play_quieter_copies_and_tidy_old_ones(self) -> None:
        full = present(self.player.path_for("complete"))
        self.player.volume = 50
        half = present(self.player.path_for("complete"))
        self.assertEqual(half.name, f"complete-v{sound.SOUND_VERSION}-vol050.wav")
        self.assertLess(loudness(half), loudness(full))
        self.player.volume = 30
        quieter = present(self.player.path_for("complete"))
        self.assertFalse(half.exists(), "the old copy was removed")
        self.assertTrue(quieter.exists())
        self.assertEqual(self.player.path_for("complete"), quieter, "reused, not rewritten")
        self.assertIn(quieter, self.player.files())
        self.assertIsNone(self.player.path_for("no such effect"))

    def test_nothing_plays_when_off_muted_silenced_or_unknown(self) -> None:
        self.player.enabled = False
        self.player.play("complete")
        self.player.enabled = True
        self.player.volume = 0
        self.player.play("complete")
        self.player.volume = 100
        self.player.play("no such effect")
        with mock.patch.dict(os.environ, {SILENT_ENV: "1"}):
            self.player.play("complete")
        self.assertEqual(self.output.played, [])

    def test_a_copy_that_cant_be_written_plays_the_original(self) -> None:
        self.player.volume = 50
        with mock.patch.object(sound, "write_scaled_wav", side_effect=OSError("disk full")):
            self.player.play("complete")
            self.assertEqual(self.player.files(), [], "nothing loadable at this volume")
        self.assertEqual(self.output.played, [present(self.player.path_for("complete")).with_name(
            f"complete-v{sound.SOUND_VERSION}.wav")])  # fmt: skip

    def test_changing_the_output_stops_the_old_one(self) -> None:
        other = Recorder()
        self.player.output = other
        self.assertEqual(self.output.stops, 1)
        self.assertIs(self.player.output, other)
        self.player.stop()
        self.assertEqual(other.stops, 1)

    def test_an_unwritable_folder_means_no_sounds_not_an_error(self) -> None:
        blocked = Path(self._dir.name) / "a file"
        blocked.write_text("not a folder", encoding="utf-8")
        player = SoundPlayer(blocked / "sounds", output=self.output)
        player.play("complete")
        self.assertEqual(self.output.played, [])


class ComboTests(unittest.TestCase):
    def test_tasks_close_together_climb_and_stop_at_the_top(self) -> None:
        combo = Combo(3)
        steps = [combo.hit(AT + timedelta(minutes=n)) for n in range(5)]
        self.assertEqual(steps, [0, 1, 2, 2, 2])
        self.assertEqual(combo.length, 3)

    def test_a_quiet_spell_or_a_clock_going_back_starts_again(self) -> None:
        combo = Combo(8)
        combo.hit(AT)
        combo.hit(AT + timedelta(minutes=1))
        self.assertEqual(combo.hit(AT + timedelta(minutes=1) + COMBO_WINDOW * 2), 0)
        self.assertEqual(combo.hit(AT - timedelta(hours=1)), 0)

    def test_undoing_takes_a_step_back(self) -> None:
        combo = Combo(8)
        combo.hit(AT)
        combo.hit(AT + timedelta(seconds=30))
        combo.take_back()
        self.assertEqual(combo.length, 1)
        self.assertEqual(combo.hit(AT + timedelta(minutes=1)), 1)
        for _ in range(5):
            combo.take_back()
        self.assertEqual(combo.length, 0)


class EffectTests(unittest.TestCase):
    def test_every_completion_name_can_be_made_and_others_cant(self) -> None:
        for rarity in Rarity:
            for step in range(COMBO_STEPS):
                for critical in (False, True):
                    for first in (False, True):
                        self.assertTrue(is_effect(completion(rarity, step, critical, first)))
        self.assertEqual(completion(Rarity.EPIC, 99), completion(Rarity.EPIC, COMBO_STEPS - 1))
        self.assertEqual(completion(Rarity.EPIC, -3), completion(Rarity.EPIC, 0))
        wrong = ["done", "done-epic", "done-shiny-1", "done-epic-1-gold", "done-epic-01"]
        wrong += ["done-epic-1-crit-crit", "done-epic-99", "nothing"]
        for name in wrong:
            self.assertFalse(is_effect(name), name)
            with self.assertRaises(KeyError):
                build(name)

    def test_rarer_and_critical_completions_are_longer(self) -> None:
        common = len(build(completion(Rarity.COMMON, 0)))
        legendary = len(build(completion(Rarity.LEGENDARY, 0)))
        critical = len(build(completion(Rarity.COMMON, 0, critical=True)))
        first = len(build(completion(Rarity.COMMON, 0, first=True)))
        self.assertGreater(legendary, common)
        self.assertGreater(critical, common)
        self.assertGreater(first, common)

    def test_higher_combo_steps_sound_different(self) -> None:
        low, high = completion(Rarity.COMMON, 0), completion(Rarity.COMMON, 4)
        self.assertNotEqual(build(low), build(high))

    def test_the_sound_for_each_outcome(self) -> None:
        self.assertEqual(reward_sound(outcome(character_level_up=3), 2), "level_up")
        self.assertEqual(reward_sound(outcome(board_cleared=True), 2), "board_cleared")
        self.assertEqual(
            reward_sound(outcome(critical=True, first_today=True), 2),
            completion(Rarity.RARE, 2, critical=True, first=True),
        )
        self.assertEqual(reward_sound(outcome(None), 1), completion(Rarity.COMMON, 1))


class RewardTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.folder = Path(self._dir.name) / "sounds"
        self.output = Recorder()
        self.player = SoundPlayer(self.folder, output=self.output)
        loud = mock.patch.dict(os.environ)
        loud.start()
        self.addCleanup(loud.stop)
        os.environ.pop(SILENT_ENV, None)

    def test_rewards_climb_the_combo_making_each_sound_when_first_played(self) -> None:
        name = completion(Rarity.RARE, 1)
        self.assertFalse((self.folder / f"{name}-v{sound.SOUND_VERSION}.wav").exists())
        self.assertEqual(self.player.reward(outcome(), AT), 1)
        self.assertEqual(self.player.reward(outcome(), AT + timedelta(seconds=20)), 2)
        self.assertEqual(
            [path.name for path in self.output.played],
            [f"{completion(Rarity.RARE, step)}-v{sound.SOUND_VERSION}.wav" for step in (0, 1)],
        )
        self.assertTrue(self.output.played[1].exists())

    def test_undo_plays_and_steps_back(self) -> None:
        self.player.reward(outcome(), AT)
        self.player.undo()
        self.assertEqual(self.player.combo.length, 0)
        self.assertEqual(self.output.played[-1].name, f"undo-v{sound.SOUND_VERSION}.wav")

    def test_files_from_an_older_version_are_tidied_away(self) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        stale = self.folder / "complete-v2.wav"
        stale.write_bytes(b"old")
        SoundPlayer(self.folder, output=self.output)
        self.assertFalse(stale.exists())


class DesktopOutputTests(unittest.TestCase):
    def setUp(self) -> None:
        self.path = Path("effect.wav")

    def test_windows_uses_winsound(self) -> None:
        winsound = mock.Mock(SND_FILENAME=1, SND_ASYNC=2, SND_NODEFAULT=4)
        with (
            mock.patch.object(sound.sys, "platform", "win32"),
            mock.patch.object(sound, "winsound", winsound, create=True),
        ):
            output = DesktopOutput()
            output.play(self.path)
            output.stop()
        self.assertEqual(
            [call.args for call in winsound.PlaySound.call_args_list],
            [(None, 0), (str(self.path), 7), (None, 0)],
        )

    def test_elsewhere_a_command_line_player_runs_and_is_stopped(self) -> None:
        process = mock.Mock()
        process.poll.return_value = None  # still playing
        with (
            mock.patch.object(sound.sys, "platform", "linux"),
            mock.patch.object(sound.shutil, "which", side_effect=[None, "/usr/bin/aplay"]),
            mock.patch.object(sound.subprocess, "Popen", return_value=process) as popen,
        ):
            output = DesktopOutput()
            output.play(self.path)
            output.stop()
        self.assertEqual(popen.call_args.args[0], ["/usr/bin/aplay", str(self.path)])
        process.terminate.assert_called_once()

    def test_macos_prefers_afplay_and_a_finished_sound_isnt_stopped(self) -> None:
        process = mock.Mock()
        process.poll.return_value = 0  # already finished
        with (
            mock.patch.object(sound.sys, "platform", "darwin"),
            mock.patch.object(sound.shutil, "which", return_value="/usr/bin/afplay") as which,
            mock.patch.object(sound.subprocess, "Popen", return_value=process),
        ):
            output = DesktopOutput()
            output.play(self.path)
            output.stop()
        which.assert_called_with("afplay")
        process.terminate.assert_not_called()

    def test_no_player_at_all_is_quiet(self) -> None:
        with (
            mock.patch.object(sound.sys, "platform", "linux"),
            mock.patch.object(sound.shutil, "which", return_value=None),
            mock.patch.object(sound.subprocess, "Popen") as popen,
        ):
            DesktopOutput().play(self.path)
        popen.assert_not_called()


if __name__ == "__main__":
    unittest.main()
