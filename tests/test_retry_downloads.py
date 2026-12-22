"""Running the Android build again when a download failed, and only then."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "retry_downloads", ROOT / "tools" / "retry_downloads.py"
)
assert _spec is not None and _spec.loader is not None
retry = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(retry)

REFUSED = (
    "Could not GET 'https://repo.maven.apache.org/x.pom'. "
    "Received status code 429 from server: Too Many Requests"
)
# Fails with the message given until it has run the number of times given.
BUILD = """
import pathlib, sys
runs = pathlib.Path(sys.argv[1])
count = len(runs.read_text()) + 1 if runs.exists() else 1
runs.write_text("x" * count)
if count < int(sys.argv[2]):
    print(sys.argv[3], file=sys.stderr)
    sys.exit(7)
print("built")
"""


class RetryDownloadsTests(unittest.TestCase):
    def build(self, passes_on: int, message: str) -> tuple[int, int, list[float]]:
        """Run a build; return its exit code, how often it ran and the waits between."""
        waits: list[float] = []
        with tempfile.TemporaryDirectory() as folder:
            runs = Path(folder) / "runs"
            command = [sys.executable, "-c", BUILD, str(runs), str(passes_on), message]
            with contextlib.redirect_stdout(io.StringIO()):
                code = retry.main(command, sleep=waits.append)
            return code, len(runs.read_text()), waits

    def test_a_build_that_passes_runs_once(self) -> None:
        self.assertEqual(self.build(1, ""), (0, 1, []))

    def test_a_refused_download_is_waited_out(self) -> None:
        self.assertEqual(self.build(3, REFUSED), (0, 3, [60, 300]))

    def test_flutters_own_words_for_it_count_too(self) -> None:
        said = "[!] Gradle threw an error while downloading artifacts from the network."
        self.assertEqual(self.build(2, said), (0, 2, [60]))

    def test_any_other_failure_is_passed_on_at_once(self) -> None:
        self.assertEqual(self.build(9, "error: ';' expected"), (7, 1, []))

    def test_it_gives_up_in_the_end(self) -> None:
        self.assertEqual(self.build(9, REFUSED), (7, 4, [60, 300, 600]))

    def test_nothing_to_run_is_refused(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(retry.main([]), 2)


class KeptDownloadsTests(unittest.TestCase):
    def test_the_release_looks_for_what_main_keeps(self) -> None:
        kept = []
        for name in ("android-downloads.yml", "release.yml"):
            text = (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
            kept.append(re.findall(r"~/\.gradle/\S+|(?<= )key: android-downloads-.*", text))
            self.assertIn("tools/retry_downloads.py python tools/build_android.py", text)
        self.assertEqual(kept[0], kept[1])
        self.assertEqual(len(kept[0]), 3)


if __name__ == "__main__":
    unittest.main()
