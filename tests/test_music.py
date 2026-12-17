"""The town theme: a quiet default, a capped top end, and starting and stopping it."""

from __future__ import annotations

import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from checks import present

from numbergoup import music
from numbergoup.domain.about import about_lines
from numbergoup.music import (
    DEFAULT_MUSIC_VOLUME,
    MUSIC_CEILING,
    CommandMusic,
    MacMusic,
    MusicPlayer,
    WindowsMusic,
    music_level,
    theme_path,
)
from numbergoup.sound import SILENT_ENV


class FakeOutput:
    """Records what the player asks for."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, ...]] = []

    def start(self, path: Path, level: float) -> None:
        self.calls.append(("start", path.name, f"{level:.4f}"))

    def set_level(self, level: float) -> None:
        self.calls.append(("level", f"{level:.4f}"))

    def stop(self) -> None:
        self.calls.append(("stop",))


class LevelTests(unittest.TestCase):
    def test_quiet_by_default_and_never_loud(self) -> None:
        self.assertLessEqual(DEFAULT_MUSIC_VOLUME, 40)
        self.assertLess(music_level(DEFAULT_MUSIC_VOLUME), 0.05, "starts low")
        self.assertEqual(music_level(100), MUSIC_CEILING)
        self.assertLessEqual(MUSIC_CEILING, 0.5, "the top end is limited")
        self.assertEqual(music_level(0), 0)
        self.assertEqual(music_level(500), MUSIC_CEILING, "out of range is clamped")
        self.assertEqual(music_level("nonsense"), MUSIC_CEILING, "as the effects' volume does")
        levels = [music_level(volume) for volume in range(0, 101, 5)]
        self.assertEqual(levels, sorted(levels))

    def test_the_theme_ships_with_the_app_and_is_credited(self) -> None:
        self.assertTrue(theme_path().is_file())
        self.assertGreater(theme_path().stat().st_size, 100_000)
        self.assertTrue(any("cynicmusic.com" in line for line in about_lines()))
        self.assertTrue(any("pixelsphere.org" in line for line in about_lines()))


class PlayerTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.path = Path(self._dir.name) / "theme.mp3"
        self.path.write_bytes(b"ID3")
        self.output = FakeOutput()
        patcher = mock.patch.dict(os.environ, {SILENT_ENV: ""})
        patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self) -> None:
        self._dir.cleanup()

    def player(self, enabled: bool = True, volume: object = 30) -> MusicPlayer:
        return MusicPlayer(enabled, volume, self.output, self.path)

    def test_starts_once_and_stops(self) -> None:
        player = self.player()
        player.start()
        player.start()
        self.assertEqual(self.output.calls, [("start", "theme.mp3", f"{music_level(30):.4f}")])
        player.stop()
        player.stop()
        self.assertEqual(self.output.calls[-1], ("stop",))
        self.assertEqual(len(self.output.calls), 2)

    def test_volume_changes_what_plays_and_zero_stops_it(self) -> None:
        player = self.player()
        player.start()
        player.set_volume(60)
        self.assertEqual(self.output.calls[-1], ("level", f"{music_level(60):.4f}"))
        player.set_volume(0)
        self.assertEqual(self.output.calls[-1], ("stop",))
        self.assertFalse(player.playing)
        player.set_volume(20)
        self.assertTrue(player.playing, "turning it up starts it again")

    def test_off_silent_or_missing_plays_nothing(self) -> None:
        self.player(enabled=False).start()
        self.player(volume=0).start()
        with mock.patch.dict(os.environ, {SILENT_ENV: "1"}):
            self.player().start()
        MusicPlayer(True, 30, self.output, self.path.with_name("missing.mp3")).start()
        self.assertEqual(self.output.calls, [])

    def test_switching_on_and_off(self) -> None:
        player = self.player(enabled=False)
        player.set_enabled(True)
        self.assertTrue(player.playing)
        player.set_enabled(False)
        self.assertFalse(player.playing)
        self.assertFalse(player.enabled)


class OutputTests(unittest.TestCase):
    def test_windows_sends_the_media_commands(self) -> None:
        output = WindowsMusic()
        sent: list[str] = []

        def send(command: str) -> int:
            sent.append(command)
            return 0

        with mock.patch.object(WindowsMusic, "_send", side_effect=send):
            output.start(Path("C:/data/town-theme.mp3"), 0.1)
            output.set_level(2.0)
            output.stop()
        self.assertTrue(sent[0].startswith('open "C:'))
        self.assertIn("setaudio numbergoup_music volume to 100", sent)
        self.assertIn("play numbergoup_music repeat", sent)
        self.assertIn("setaudio numbergoup_music volume to 1000", sent, "clamped to full")
        self.assertEqual(sent[-2:], ["stop numbergoup_music", "close numbergoup_music"])

    def test_windows_refuses_a_path_that_would_break_the_command(self) -> None:
        output = WindowsMusic()
        with mock.patch.object(WindowsMusic, "_send") as send:
            output.start(Path('C:/data/a" b.mp3'), 0.1)
        send.assert_not_called()

    def test_windows_gives_up_quietly_if_it_cannot_open(self) -> None:
        output = WindowsMusic()
        with mock.patch.object(WindowsMusic, "_send", return_value=263) as send:
            output.start(Path("C:/data/town-theme.mp3"), 0.1)
            output.stop()
        self.assertEqual(send.call_count, 1, "nothing else is sent after a failed open")

    def test_other_systems_use_an_installed_player(self) -> None:
        path = Path("/data/town-theme.mp3")
        with mock.patch.object(music.shutil, "which", side_effect=lambda n: f"/usr/bin/{n}"):
            command = CommandMusic.command(path, 0.5)
        self.assertEqual(
            command, ["/usr/bin/mpg123", "-q", "--loop", "-1", "-f", "16384", str(path)]
        )
        with mock.patch.object(
            music.shutil,
            "which",
            side_effect=lambda n: "/usr/bin/ffplay" if n == "ffplay" else None,
        ):
            ffplay = present(CommandMusic.command(path, 0.25))
        self.assertEqual(ffplay[:3], ["/usr/bin/ffplay", "-nodisp", "-loglevel"])
        self.assertIn("25", ffplay)
        with mock.patch.object(music.shutil, "which", return_value=None):
            self.assertIsNone(CommandMusic.command(path, 0.5))


class FakeRun:
    """A player process that ends when told to, with the exit code it's given."""

    def __init__(self, code: int) -> None:
        self.code = code
        self.ended = threading.Event()
        self.terminated = False

    def wait(self) -> int:
        self.ended.wait(5)
        return self.code

    def poll(self) -> int | None:
        return self.code if self.ended.is_set() else None

    def terminate(self) -> None:
        self.terminated = True
        self.code = -15
        self.ended.set()


class MacMusicTests(unittest.TestCase):
    def setUp(self) -> None:
        self.runs: list[FakeRun] = []
        self.commands: list[list[str]] = []
        self.started = threading.Semaphore(0)
        self.codes = [0, 0, 0]  # the exit code each run will end with, in turn

        def popen(command: list[str], **_kwargs: object) -> FakeRun:
            self.commands.append(command)
            run = FakeRun(self.codes.pop(0) if self.codes else 0)
            self.runs.append(run)
            self.started.release()
            return run

        patcher = mock.patch.object(music.subprocess, "Popen", side_effect=popen)
        patcher.start()
        self.addCleanup(patcher.stop)

    def wait_for_runs(self, count: int) -> None:
        for _ in range(count):
            self.assertTrue(self.started.acquire(timeout=5), "the player was started")

    def test_a_mac_plays_with_afplay_at_the_level(self) -> None:
        self.assertIsInstance(music.default_output("darwin"), MacMusic)
        self.assertIsInstance(music.default_output("win32"), WindowsMusic)
        self.assertIsInstance(music.default_output("linux"), CommandMusic)
        output = MacMusic()
        path = Path("/data/town-theme.mp3")
        self.assertEqual(output.command(path, 0.25), ["/usr/bin/afplay", "-v", "0.250", str(path)])
        self.assertEqual(output.command(path, 3.0)[2], "1.000", "clamped to full")

    def test_it_plays_again_each_time_the_file_ends_until_stopped(self) -> None:
        output = MacMusic()
        output.start(Path("/data/town-theme.mp3"), 0.1)
        self.wait_for_runs(1)
        self.runs[0].ended.set()  # the file played to its end
        self.wait_for_runs(1)
        output.stop()
        self.assertTrue(self.runs[1].terminated)
        self.assertFalse(self.started.acquire(timeout=0.3), "nothing starts after a stop")

    def test_a_new_level_starts_it_again_at_that_level(self) -> None:
        output = MacMusic()
        output.start(Path("/data/town-theme.mp3"), 0.1)
        self.wait_for_runs(1)
        output.set_level(0.3)
        self.wait_for_runs(1)
        self.assertTrue(self.runs[0].terminated)
        self.assertEqual(self.commands[-1][2], "0.300")
        output.stop()

    def test_a_failing_player_is_not_started_over_and_over(self) -> None:
        self.codes = [1]
        output = MacMusic()
        output.start(Path("/data/town-theme.mp3"), 0.1)
        self.wait_for_runs(1)
        self.runs[0].ended.set()
        self.assertFalse(self.started.acquire(timeout=0.3), "a failed run ends the loop")
        output.stop()

    def test_with_no_player_it_stays_quiet(self) -> None:
        output = MacMusic()
        with mock.patch.object(music.subprocess, "Popen", side_effect=OSError("no afplay")):
            output.start(Path("/data/town-theme.mp3"), 0.1)
            output.set_level(0.2)  # nothing playing: nothing to restart
        output.stop()


if __name__ == "__main__":
    unittest.main()
