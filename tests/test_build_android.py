"""The Android build script's version numbers and release-signing checks (nothing is built)."""

from __future__ import annotations

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")

SCRIPT = Path(__file__).resolve().parent.parent / "tools" / "build_android.py"
_spec = importlib.util.spec_from_file_location("build_android", SCRIPT)
assert _spec is not None and _spec.loader is not None
build = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build)


class BuildAndroidTests(unittest.TestCase):
    def test_build_numbers_grow_with_the_version(self) -> None:
        self.assertEqual(build.build_number("0.1.0"), 100)
        versions = ["0.1.0", "0.1.1", "0.2.0", "0.10.3", "1.0.0"]
        numbers = [build.build_number(v) for v in versions]
        self.assertEqual(numbers, sorted(numbers))
        self.assertRegex(build.project_version(), r"^\d+\.\d+\.\d+")

    def test_a_release_needs_every_signing_setting_and_the_keystore(self) -> None:
        self.assertIn("FLET_ANDROID_SIGNING_KEY_STORE", build.signing_problem({}))
        with tempfile.TemporaryDirectory() as folder:
            keystore = Path(folder) / "upload.jks"
            settings = dict.fromkeys(build.SIGNING_SETTINGS, "x")
            settings["FLET_ANDROID_SIGNING_KEY_STORE"] = str(keystore)
            self.assertIn("doesn't point at", build.signing_problem(settings))
            keystore.write_bytes(b"")
            self.assertEqual(build.signing_problem(settings), "")
            del settings["FLET_ANDROID_SIGNING_KEY_PASSWORD"]
            self.assertIn("FLET_ANDROID_SIGNING_KEY_PASSWORD", build.signing_problem(settings))

    def test_the_build_leaves_no_gradle_or_kotlin_daemon_running(self) -> None:
        options = build.build_environment({"PATH": "x"})["GRADLE_OPTS"].split()
        self.assertIn("-Dorg.gradle.daemon=false", options)
        self.assertIn(
            "-Dorg.gradle.project.kotlin.compiler.execution.strategy=in-process", options
        )
        given = build.build_environment({"GRADLE_OPTS": "-Xmx4g"})
        self.assertEqual(given["GRADLE_OPTS"].split()[0], "-Xmx4g", "kept, not replaced")


if __name__ == "__main__":
    unittest.main()
