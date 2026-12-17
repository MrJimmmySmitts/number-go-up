"""The iPhone build script and its workflow (nothing is built: that needs a Mac)."""

from __future__ import annotations

import importlib.util
import io
import os
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.append(str(TOOLS))  # build_ios imports build_android beside it, as when run
_spec = importlib.util.spec_from_file_location("build_ios", TOOLS / "build_ios.py")
assert _spec is not None and _spec.loader is not None
build = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build)

try:
    import yaml
except ImportError:  # only the workflow test needs it
    yaml = None


class CommandTests(unittest.TestCase):
    def test_each_target_runs_its_flet_build_unsigned(self) -> None:
        simulator = build.flet_command("simulator", "0.11.0", [])
        self.assertEqual(simulator[:3], ["flet", "build", "ios-simulator"])
        device = build.flet_command("device", "0.11.0", ["--verbose"])
        self.assertEqual(device[:3], ["flet", "build", "ipa"])
        self.assertEqual(device[-1], "--verbose")
        self.assertIn("1100", device, "the build number, as Android's")
        for command in (simulator, device):
            self.assertFalse(any(part.startswith("--ios-") for part in command), "unsigned")

    def run_main(self, arguments: list[str], platform: str = "darwin") -> tuple[int, Any]:
        with (
            mock.patch.object(build.sys, "platform", platform),
            mock.patch.object(build, "copy_core") as copy,
            mock.patch.object(build.subprocess, "call", return_value=0) as call,
            mock.patch.object(build, "zip_app", side_effect=self.zipped),
            mock.patch.object(build, "built_app", return_value=Path("Runner.app")),
            mock.patch.object(build, "DIST", Path(self._dir.name)),
            mock.patch("sys.stdout", io.StringIO()),
            mock.patch("sys.stderr", io.StringIO()),
        ):
            code = build.main(arguments)
        return code, (copy, call)

    @staticmethod
    def zipped(_app: Path, target: Path, *, as_ipa: bool) -> None:
        target.write_bytes(b"ipa" if as_ipa else b"zip")

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)

    def test_it_builds_only_on_a_mac_and_only_a_named_target(self) -> None:
        code, (copy, call) = self.run_main(["device"], platform="win32")
        self.assertEqual(code, 2)
        copy.assert_not_called()
        for wrong in ([], ["simulator", "device"], ["phone"]):
            code, (_copy, call) = self.run_main(wrong)
            self.assertEqual(code, 2, wrong)
            call.assert_not_called()

    def test_a_build_copies_the_core_first_then_runs_flet(self) -> None:
        code, (copy, call) = self.run_main(["simulator"])
        self.assertEqual(code, 0)
        copy.assert_called_once_with()
        self.assertEqual(call.call_args.args[0][:3], ["flet", "build", "ios-simulator"])
        made = sorted(path.name for path in Path(self._dir.name).iterdir())
        self.assertEqual(len(made), 1)
        self.assertRegex(made[0], r"^NumberGoUp-\d+\.\d+\.\d+-ios-simulator\.zip$")
        self.assertEqual(self.run_main(["device"])[0], 0)
        self.assertTrue(any(p.suffix == ".ipa" for p in Path(self._dir.name).iterdir()))

    def test_the_app_is_found_in_the_archive_for_a_device(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            mobile = Path(folder)
            app = mobile / "build" / "ipa" / "x.xcarchive" / "Products" / "Applications"
            (app / "Runner.app").mkdir(parents=True)
            with mock.patch.object(build, "MOBILE", mobile):
                self.assertEqual(build.built_app("device"), app / "Runner.app")
                with self.assertRaises(SystemExit):
                    build.built_app("simulator")


class ConfigTests(unittest.TestCase):
    def test_the_phone_app_says_why_it_uses_the_local_network(self) -> None:
        with (ROOT / "mobile" / "pyproject.toml").open("rb") as stream:
            flet = tomllib.load(stream)["tool"]["flet"]
        reason = flet["ios"]["info"]["NSLocalNetworkUsageDescription"]
        self.assertIn("sync", reason)
        self.assertEqual(flet["org"], "com.alloworld", "the same app id as Android's")

    @unittest.skipIf(yaml is None, "PyYAML isn't installed")
    def test_the_workflow_runs_by_hand_reads_only_and_keeps_what_it_made(self) -> None:
        text = (ROOT / ".github" / "workflows" / "ios.yml").read_text(encoding="utf-8")
        assert yaml is not None
        flow = yaml.safe_load(text)
        on = flow.pop(True, flow.get("on"))  # YAML reads a bare `on` as true
        self.assertEqual(set(on), {"workflow_dispatch", "pull_request"}, "never a push or tag")
        self.assertIn("tools/build_ios.py", on["pull_request"]["paths"], "only the iOS build's")
        self.assertEqual(flow["permissions"], {"contents": "read"})
        self.assertNotIn("secrets.", text, "nothing is signed")
        jobs = flow["jobs"]
        runs = {
            name: "\n".join(step.get("run", "") for step in job["steps"])
            for name, job in jobs.items()
        }
        self.assertIn("build_ios.py simulator", runs["simulator"])
        self.assertIn("xcrun simctl launch", runs["simulator"])
        self.assertIn("CFBundleExecutable", runs["simulator"], "the log is the app's own")
        self.assertNotIn('"Runner"', runs["simulator"], "Flet's app isn't called Runner")
        self.assertIn("build_ios.py device", runs["device"])
        for job in jobs.values():
            self.assertTrue(job["runs-on"].startswith("macos"))


if __name__ == "__main__":
    unittest.main()
