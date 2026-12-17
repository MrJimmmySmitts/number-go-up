"""Music: the town theme, looping quietly behind the Town Square.

The theme is "Town Theme" by cynicmusic.com (pixelsphere.org), kept as
``data/music/town-theme.mp3``. A :class:`MusicPlayer` loops it through a
:class:`MusicOutput`, at a volume that starts low and never gets loud:
:func:`music_level` maps the 0 to 100 setting onto 0 to :data:`MUSIC_CEILING` of
full volume, squared so the slider feels even.

The desktop's sound effects play through ``winsound``, which can't play MP3s and
plays one sound at a time, so on Windows the music plays through Windows' own media
interface (MCI, :class:`WindowsMusic`) alongside them. A Mac plays it with its own
``afplay`` (:class:`MacMusic`). Elsewhere it uses ``mpg123`` or ``ffplay`` if one is
installed (:class:`CommandMusic`), and is silent otherwise.
"""

from __future__ import annotations

import contextlib
import os
import shutil
import subprocess
import sys
import threading
from importlib import resources
from pathlib import Path
from typing import Protocol

from numbergoup.sound import SILENT_ENV, clamp_volume

MUSIC_CEILING = 0.35
"""The loudest the music gets, as a share of full volume: a background, never in front."""
DEFAULT_MUSIC_VOLUME = 30
"""The music's volume setting to start with (0 to 100), which is quiet."""
MUSIC_FILE = "town-theme.mp3"


def theme_path() -> Path:
    """Return where the town theme is, inside the package's data."""
    return Path(str(resources.files("numbergoup").joinpath("data", "music", MUSIC_FILE)))


def music_level(volume: object) -> float:
    """Return the share of full volume (0 to :data:`MUSIC_CEILING`) for a 0 to 100 setting."""
    return MUSIC_CEILING * (clamp_volume(volume) / 100) ** 2


class MusicOutput(Protocol):
    """Something that loops a music file in the background."""

    def start(self, path: Path, level: float) -> None:
        """Start looping ``path`` at ``level`` (0 to 1 of full volume)."""
        ...

    def set_level(self, level: float) -> None:
        """Change the volume of what's playing."""
        ...

    def stop(self) -> None:
        """Stop the music."""
        ...


class WindowsMusic:
    """Loops an MP3 through Windows' media control interface (``winmm``'s MCI)."""

    ALIAS = "numbergoup_music"

    def __init__(self) -> None:
        """Start with nothing open."""
        self._open = False

    @staticmethod
    def _send(command: str) -> int:
        import ctypes  # noqa: PLC0415 - Windows only, loaded when used

        windll = ctypes.windll  # type: ignore[attr-defined]  # Windows only
        return int(windll.winmm.mciSendStringW(command, None, 0, None))

    def start(self, path: Path, level: float) -> None:
        """Open ``path`` and loop it at ``level``."""
        self.stop()
        if '"' in str(path):  # the command quotes the path; our own data folder never has one
            return
        if self._send(f'open "{path}" type mpegvideo alias {self.ALIAS}') != 0:
            return
        self._open = True
        self.set_level(level)
        self._send(f"play {self.ALIAS} repeat")

    def set_level(self, level: float) -> None:
        """Set the volume, from 0 to 1 (MCI counts 0 to 1000)."""
        if self._open:
            self._send(
                f"setaudio {self.ALIAS} volume to {round(min(max(level, 0.0), 1.0) * 1000)}"
            )

    def stop(self) -> None:
        """Stop and close the music."""
        if self._open:
            self._send(f"stop {self.ALIAS}")
            self._send(f"close {self.ALIAS}")
            self._open = False


class CommandMusic:
    """Loops an MP3 with ``mpg123`` or ``ffplay``, whichever is installed."""

    def __init__(self) -> None:
        """Start with nothing playing."""
        self._process: subprocess.Popen[bytes] | None = None
        self._path: Path | None = None

    @staticmethod
    def command(path: Path, level: float) -> list[str] | None:
        """Return the command that loops ``path`` at ``level``, or ``None`` with no player."""
        share = min(max(level, 0.0), 1.0)
        mpg123 = shutil.which("mpg123")
        if mpg123:
            return [mpg123, "-q", "--loop", "-1", "-f", str(round(share * 32768)), str(path)]
        ffplay = shutil.which("ffplay")
        if ffplay:
            volume = str(round(share * 100))
            return [ffplay, "-nodisp", "-loglevel", "quiet", "-loop", "0", "-volume", volume,
                    str(path)]  # fmt: skip
        return None

    def start(self, path: Path, level: float) -> None:
        """Start looping ``path`` at ``level``."""
        self.stop()
        self._path = path
        command = self.command(path, level)
        if command is None:
            return
        with contextlib.suppress(OSError):
            # A fixed player program found on PATH, our own file, no shell.
            self._process = subprocess.Popen(  # noqa: S603 - fixed player, own file, no shell
                command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )

    def set_level(self, level: float) -> None:
        """Change the volume (these players take it only when they start, so restart)."""
        if self._process is not None and self._path is not None:
            self.start(self._path, level)

    def stop(self) -> None:
        """Stop the player."""
        if self._process is not None and self._process.poll() is None:
            with contextlib.suppress(OSError):
                self._process.terminate()
        self._process = None


class MacMusic:
    """Loops an MP3 with macOS's own ``afplay``, which plays a file once: so, again and again.

    Each run is watched from a thread of its own, which starts the next when one
    ends. A run that fails (an exit code other than 0) ends the loop, so a broken
    player isn't started over and over; one this stops is never started again.
    """

    PLAYER = "/usr/bin/afplay"
    """Where every Mac has the player: a full path, so nothing on PATH stands in for it."""

    def __init__(self, player: str = PLAYER) -> None:
        """Start with nothing playing (``player`` is for tests)."""
        self._player = player
        self._lock = threading.Lock()
        self._process: subprocess.Popen[bytes] | None = None
        self._path: Path | None = None
        self._level = 0.0
        self._run = 0  # counts starts and stops: a loop whose number has passed ends

    def command(self, path: Path, level: float) -> list[str]:
        """Return the command that plays ``path`` once at ``level`` (afplay's 1 is full)."""
        share = min(max(level, 0.0), 1.0)
        return [self._player, "-v", f"{share:.3f}", str(path)]

    def start(self, path: Path, level: float) -> None:
        """Start looping ``path`` at ``level``."""
        self.stop()
        with self._lock:
            self._path, self._level = path, level
            run = self._run
        threading.Thread(target=self._loop, args=(run,), daemon=True).start()

    def _loop(self, run: int) -> None:
        """Play the file over and over until stopped, or until a run fails."""
        while True:
            with self._lock:
                if run != self._run or self._path is None:
                    return
                try:
                    # The system's own player, by its full path, our own file, no shell.
                    process = subprocess.Popen(  # noqa: S603 - fixed player, own file, no shell
                        self.command(self._path, self._level),
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                except OSError:
                    return
                self._process = process
            if process.wait() != 0:
                return

    def set_level(self, level: float) -> None:
        """Change the volume (afplay takes it only when it starts, so start again)."""
        if self._path is not None and self._process is not None:
            self.start(self._path, level)

    def stop(self) -> None:
        """Stop the player, and the loop that would start it again."""
        with self._lock:
            self._run += 1
            process, self._process = self._process, None
        if process is not None and process.poll() is None:
            with contextlib.suppress(OSError):
                process.terminate()


def default_output(platform: str = sys.platform) -> MusicOutput:
    """Return the music output for this computer (``platform`` as ``sys.platform`` names it)."""
    if platform == "win32":
        return WindowsMusic()
    if platform == "darwin":
        return MacMusic()
    return CommandMusic()


class MusicPlayer:
    """Loops the town theme quietly, with its own on/off and volume."""

    def __init__(
        self,
        enabled: bool = True,
        volume: object = DEFAULT_MUSIC_VOLUME,
        output: MusicOutput | None = None,
        path: Path | None = None,
    ) -> None:
        """Get ready to play (call :meth:`start` to begin)."""
        self._enabled = enabled
        self._volume = clamp_volume(volume)
        self._output = output if output is not None else default_output()
        self._path = path if path is not None else theme_path()
        self.playing = False

    @property
    def enabled(self) -> bool:
        """Return whether the music is switched on."""
        return self._enabled

    @property
    def volume(self) -> int:
        """Return the volume setting, 0 to 100 (100 is still quiet: see the ceiling)."""
        return self._volume

    def start(self) -> None:
        """Start the music, if it's on, audible, and not silenced for tests."""
        if self.playing or not self._enabled or self._volume == 0:
            return
        if os.environ.get(SILENT_ENV) or not self._path.exists():
            return
        self._output.start(self._path, music_level(self._volume))
        self.playing = True

    def stop(self) -> None:
        """Stop the music."""
        if self.playing:
            self._output.stop()
            self.playing = False

    def set_enabled(self, enabled: bool) -> None:
        """Switch the music on or off."""
        self._enabled = enabled
        if enabled:
            self.start()
        else:
            self.stop()

    def set_volume(self, volume: object) -> None:
        """Change the volume; 0 stops the music, and anything above starts it again."""
        self._volume = clamp_volume(volume)
        if self._volume == 0:
            self.stop()
        elif self.playing:
            self._output.set_level(music_level(self._volume))
        else:
            self.start()
