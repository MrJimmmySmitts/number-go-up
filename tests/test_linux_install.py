"""Tests for tools/linux_install.py (task linux): where it installs, and what it refuses.

Nothing is built: the install is tried on a fake bundle, into a temporary home.
"""

from __future__ import annotations

import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

os.environ.setdefault("NUMBERGOUP_SILENT", "1")

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "tools" / "linux_install.py"
_spec = importlib.util.spec_from_file_location("linux_install", SCRIPT)
assert _spec is not None and _spec.loader is not None
tool = importlib.util.module_from_spec(_spec)
sys.modules["linux_install"] = tool  # its dataclass looks its module up
_spec.loader.exec_module(tool)


class LinuxInstallTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.home = self.root / "home"
        self.bundle = self.root / "bundle"
        (self.bundle / "_internal").mkdir(parents=True)
        (self.bundle / "NumberGoUp").write_text("new", encoding="utf-8")
        (self.bundle / "_internal" / "lib.so").write_text("lib", encoding="utf-8")

    def test_places_are_the_users_own(self) -> None:
        places = tool.Places.for_user(self.home, {})
        self.assertEqual(places.program, self.home / ".local" / "lib" / "number-go-up")
        self.assertEqual(places.launcher, self.home / ".local" / "bin" / "numbergoup")
        self.assertEqual(
            places.menu_entry,
            self.home / ".local" / "share" / "applications" / "numbergoup.desktop",
        )
        xdg = tool.Places.for_user(self.home, {"XDG_DATA_HOME": str(self.root / "data")})
        self.assertEqual(xdg.menu_entry.parent, self.root / "data" / "applications")

    def test_it_installs_over_the_old_copy_and_leaves_profiles_alone(self) -> None:
        places = tool.Places.for_user(self.home, {})
        places.program.mkdir(parents=True)
        (places.program / "stale.txt").write_text("old", encoding="utf-8")
        profiles = self.home / ".local" / "share" / "numbergoup"
        profiles.mkdir(parents=True)
        (profiles / "profile.db").write_text("mine", encoding="utf-8")
        program = tool.install(self.bundle, places)
        self.assertEqual(program.read_text(encoding="utf-8"), "new")
        self.assertTrue((places.program / "_internal" / "lib.so").is_file())
        self.assertFalse((places.program / "stale.txt").exists(), "the old copy is replaced")
        self.assertFalse(places.program.with_name("number-go-up.new").exists())
        self.assertEqual((profiles / "profile.db").read_text(encoding="utf-8"), "mine")
        self.assertIn(f'exec "{program}" "$@"', places.launcher.read_text(encoding="utf-8"))
        entry = places.menu_entry.read_text(encoding="utf-8")
        self.assertIn(f'Exec="{program}"\n', entry)
        self.assertIn(f"Icon={places.icon}\n", entry)
        self.assertIn("Name=Number Go Up\n", entry)
        self.assertTrue(places.icon.is_file())

    def test_no_bundle_no_install(self) -> None:
        places = tool.Places.for_user(self.home, {})
        with self.assertRaises(SystemExit):
            tool.install(self.root / "missing", places)
        self.assertFalse(places.program.exists())

    def test_it_sees_the_app_running(self) -> None:
        proc = self.root / "proc"
        for pid, name in (("1", "systemd"), ("42", "python3")):
            (proc / pid).mkdir(parents=True)
            (proc / pid / "comm").write_text(f"{name}\n", encoding="utf-8")
        (proc / "self").mkdir()
        self.assertFalse(tool.running(proc))
        (proc / "77").mkdir()
        (proc / "77" / "comm").write_text("NumberGoUp\n", encoding="utf-8")
        self.assertTrue(tool.running(proc))

    def test_it_is_for_linux_and_waits_for_the_app_to_close(self) -> None:
        with mock.patch.object(tool, "build") as build:
            self.assertEqual(tool.main([], platform="win32"), 2)
            with mock.patch.object(tool, "running", return_value=True):
                self.assertEqual(tool.main([], platform="linux"), 1)
            build.assert_not_called()
            with mock.patch.object(tool, "running", return_value=True):
                self.assertEqual(tool.main(["--no-install"], platform="linux"), 0)
            build.assert_called_once()

    def test_the_task_runs_it_on_linux_only(self) -> None:
        tasks = yaml.safe_load((ROOT / "Taskfile.yml").read_text(encoding="utf-8"))["tasks"]
        self.assertEqual(tasks["linux"]["platforms"], ["linux"])
        self.assertIn("tools/linux_install.py", tasks["linux"]["cmds"][0])


if __name__ == "__main__":
    unittest.main()
