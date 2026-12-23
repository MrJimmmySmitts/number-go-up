"""The release tooling: the tag check, the Android bundle option, requirements and workflows."""

from __future__ import annotations

import importlib.util
import io
import os
import re
import shutil
import tempfile
import tomllib
import unittest
from pathlib import Path
from types import ModuleType
from typing import Any
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")

try:
    import yaml
except ImportError:  # only the workflow tests need it
    yaml = None  # type: ignore[assignment]

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"


def load_tool(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


release_check = load_tool("release_check")
build_android = load_tool("build_android")


def requirement_names(path: Path) -> dict[str, str]:
    """Return each requirement in ``path`` (following ``-r``), name to the whole line."""
    found: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = re.split(r"(?:^|\s)#", line)[0].strip()  # a comment, not a URL's #fragment
        if line.startswith("-r "):
            found |= requirement_names(path.parent / line[3:].strip())
        elif line:
            name = re.split(r"[<>=\[ ]", line)[0].lower()
            found[name] = line
    return found


class ReleaseCheckTests(unittest.TestCase):
    def test_the_tag_must_match_every_version(self) -> None:
        found = release_check.versions()
        version = found["pyproject.toml"]
        self.assertEqual(set(found.values()), {version}, "one version everywhere")
        self.assertEqual(release_check.problems(f"v{version}", found), [])
        wrong = release_check.problems("v9.9.9", found)
        self.assertEqual(len(wrong), 3)
        self.assertIn(f"mobile/pyproject.toml says {version}, not 9.9.9.", wrong)
        self.assertIn("isn't a version tag", release_check.problems("0.3.0", found)[0])
        self.assertIn("isn't a version tag", release_check.problems("v0.3", found)[0])

    def test_main_says_what_to_do(self) -> None:
        version = release_check.versions()["pyproject.toml"]
        with mock.patch("sys.stdout", io.StringIO()) as shown:
            self.assertEqual(release_check.main([f"v{version}"]), 0)
        self.assertIn("matches", shown.getvalue())
        with mock.patch("sys.stderr", io.StringIO()) as shown:
            self.assertEqual(release_check.main(["v9.9.9"]), 1)
            self.assertEqual(release_check.main([]), 2)
        self.assertIn("Bump the version", shown.getvalue())


class AndroidBundleTests(unittest.TestCase):
    def build(self, *arguments: str) -> list[str]:
        with (
            mock.patch.object(build_android, "copy_core"),
            mock.patch.object(build_android.subprocess, "call", return_value=0) as call,
            mock.patch("sys.stdout", io.StringIO()),
        ):
            self.assertEqual(build_android.main(list(arguments)), 0)
        return list(call.call_args.args[0])

    def test_aab_builds_the_play_store_bundle(self) -> None:
        self.assertEqual(self.build()[:3], ["flet", "build", "apk"])
        command = self.build("--aab", "arm64-v8a")
        self.assertEqual(command[:3], ["flet", "build", "aab"])
        self.assertNotIn("--aab", command, "it isn't passed on to flet")
        self.assertEqual(command[-2:], ["--arch", "arm64-v8a"])

    def test_kits_copies_the_libraries_of_alloworld_kits_from_a_copy_of_it(self) -> None:
        with (
            mock.patch.object(build_android, "copy_core") as copy,
            mock.patch.object(build_android.subprocess, "call", return_value=0) as call,
            mock.patch("sys.stdout", io.StringIO()) as shown,
        ):
            self.assertEqual(build_android.main(["--kits=some/kits", "arm64-v8a"]), 0)
        self.assertEqual(copy.call_args.args[0], Path("some/kits").resolve())
        self.assertFalse(any("kits" in part for part in call.call_args.args[0]), "not flet's")
        self.assertIn("not a release", shown.getvalue())

    def test_the_kits_are_taken_from_the_copy_and_the_games_as_installed(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            kits = Path(folder)
            for name in build_android.KITS:
                (kits / name / "src" / name).mkdir(parents=True)
            sources = build_android.library_sources(kits)
            for name in build_android.LIBRARIES:
                with self.subTest(name):
                    copied = sources[name].is_relative_to(kits)
                    self.assertEqual(copied, name in build_android.KITS)
            shutil.rmtree(kits / "arcadeshell")
            with self.assertRaises(SystemExit):
                build_android.library_sources(kits)


class RequirementsTests(unittest.TestCase):
    def test_the_app_requirements_match_pyproject(self) -> None:
        with (ROOT / "pyproject.toml").open("rb") as stream:
            declared = tomllib.load(stream)["project"]["dependencies"]
        listed = requirement_names(ROOT / "requirements" / "app.txt")
        self.assertEqual(sorted(listed.values()), sorted(declared))

    def test_every_library_is_pinned_to_a_release_of_the_kits(self) -> None:
        # The games ask for the kits by version range, so the app pins each library itself,
        # those the games use from one tag; sealbox, the app's alone, may come from another.
        listed = requirement_names(ROOT / "requirements" / "app.txt")
        kits = "git+https://github.com/MrJimmmySmitts/alloworld-kits@"
        tags = {}
        for name in ("arcadekit", "sketchkit", "arcadeshell", "savekit", "recordkit", "sealbox"):
            line = listed[name]
            self.assertTrue(line.startswith(f"{name}") and f"@ {kits}v" in line, line)
            self.assertTrue(line.endswith(f"#subdirectory={name}"), line)
            tags[name] = line.split("@")[2].split("#")[0]
        shared = {tags[name] for name in ("arcadekit", "sketchkit", "arcadeshell", "savekit")}
        self.assertEqual(len(shared), 1, "the libraries the games share, from the same tag")

    def test_the_phone_versions_match_mobile_pyproject(self) -> None:
        with (ROOT / "mobile" / "pyproject.toml").open("rb") as stream:
            declared = tomllib.load(stream)["project"]["dependencies"]
        pins = {re.split(r"[<>=]", d)[0].lower(): d for d in declared}
        for name in ("build-android.txt", "dev.txt"):
            listed = requirement_names(ROOT / "requirements" / name)
            for package in ("flet", "flet-audio"):
                with self.subTest(name, package=package):
                    version = pins[package].split("==")[1]
                    self.assertTrue(listed[package].endswith(f"=={version}"), listed[package])

    def test_the_android_build_installs_every_library_it_copies(self) -> None:
        listed = requirement_names(ROOT / "requirements" / "build-android.txt")
        for name in build_android.LIBRARIES:
            with self.subTest(name):
                self.assertIn(name, listed, "the release's Android job installs only this file")

    def test_the_build_and_check_tools_are_pinned(self) -> None:
        desktop = requirement_names(ROOT / "requirements" / "build-desktop.txt")
        self.assertIn("==", desktop["pyinstaller"])
        dev = requirement_names(ROOT / "requirements" / "dev.txt")
        tools = ["pytest", "ruff", "mypy", "pyyaml", "vulture", "radon", "deptry", "pip-audit"]
        for tool in [*tools, "bandit"]:
            self.assertIn("==", dev[tool], tool)


@unittest.skipIf(yaml is None, "PyYAML isn't installed")
class WorkflowTests(unittest.TestCase):
    def load(self, name: str) -> dict[str, Any]:
        loaded = yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))
        loaded["on"] = loaded.pop(True, loaded.get("on"))  # YAML reads a bare `on` as true
        return loaded

    def commands(self, job: dict[str, Any]) -> str:
        return "\n".join(step.get("run", "") for step in job["steps"])

    def test_checks_run_the_tests_ruff_and_mypy(self) -> None:
        flow = self.load("checks.yml")
        self.assertNotIn("push", flow["on"], "a merge isn't checked again")
        self.assertIn("ready_for_review", flow["on"]["pull_request"]["types"])
        self.assertIn("workflow_dispatch", flow["on"])
        self.assertEqual(flow["permissions"], {"contents": "read"})
        checks = flow["jobs"]["checks"]
        self.assertEqual(checks["name"], "Checks (Linux)", "the check main's ruleset requires")
        for command in ("task ci:lint", "task cov", "task audit:refs"):
            self.assertIn(command, self.commands(checks))
        for job in ("test", "security"):  # (weekly and by hand, never on a pull request)
            self.assertEqual(flow["jobs"][job]["if"], "github.event_name != 'pull_request'")
        self.assertIn("task ci:test", self.commands(flow["jobs"]["test"]))
        systems = flow["jobs"]["test"]["strategy"]["matrix"]["os"]
        for system in ("ubuntu", "windows", "macos"):
            self.assertTrue(any(s.startswith(system) for s in systems), system)
        self.assertIn("task ci:security", self.commands(flow["jobs"]["security"]))
        self.assertIn("schedule", flow["on"], "weekly, for vulnerabilities found since")
        self.assertEqual(flow["env"]["NUMBERGOUP_SILENT"], "1")

    def test_cis_tasks_run_the_tests_ruff_and_mypy(self) -> None:
        tasks = yaml.safe_load((ROOT / "Taskfile.yml").read_text(encoding="utf-8"))["tasks"]

        def commands(name: str) -> str:
            """Return every command ``name`` runs, following the tasks it calls."""
            found = []
            for command in tasks[name]["cmds"]:
                if isinstance(command, dict) and "task" in command:
                    found.append(commands(command["task"]))
                else:
                    found.append(command["cmd"] if isinstance(command, dict) else command)
            return "\n".join(found)

        lint = commands("ci:lint")
        for command in ("ruff check .", "ruff format --check .", "mypy", "dead.py", "deps"):
            self.assertIn(command, lint)
        tests = commands("ci:test")
        self.assertIn("pytest -q -p no:cacheprovider -n auto tests", tests)
        self.assertIn("bench_frames.py", tests)
        security = commands("ci:security")
        for tool in ("pip_audit", "bandit"):
            self.assertIn(tool, security)
        self.assertIn("bandit", lint, "unsafe patterns fail the lint job too")
        self.assertEqual(tasks["test"]["env"]["QT_QPA_PLATFORM"], "offscreen")

    def test_a_tag_builds_everything_into_a_draft(self) -> None:
        flow = self.load("release.yml")
        self.assertEqual(flow["on"]["push"]["tags"], ["v*"])
        self.assertIn("workflow_dispatch", flow["on"])
        jobs = flow["jobs"]
        self.assertIn("tools/release_check.py", self.commands(jobs["check"]))
        systems = {entry["os"] for entry in jobs["desktop"]["strategy"]["matrix"]["include"]}
        self.assertTrue(any(s.startswith("windows") for s in systems))
        self.assertTrue(any(s.startswith("ubuntu") for s in systems))
        self.assertIn("tools/build_desktop.py", self.commands(jobs["desktop"]))
        self.assertEqual(set(jobs), {"check", "desktop", "android", "release"})
        self.assertFalse(any(s.startswith("macos") for s in systems), "left out of the releases")
        android = self.commands(jobs["android"])
        self.assertIn("build_android.py --release arm64-v8a", android)
        self.assertIn("check_android_build.py", android)
        self.assertNotIn("--aab", android, "the Play Store is on hold")
        self.assertIn('rm -f "$RUNNER_TEMP/upload.jks"', android)
        release = jobs["release"]
        self.assertEqual(set(release["needs"]), {"desktop", "android"})
        self.assertNotIn("always()", release["if"], "a failed build makes no draft")
        self.assertEqual(release["permissions"], {"contents": "write"})
        self.assertIn("--draft", self.commands(release))
        self.assertEqual(flow["permissions"], {"contents": "read"}, "only the release writes")

    def test_the_mac_build_is_apart_from_the_releases(self) -> None:
        flow = self.load("mac.yml")
        self.assertEqual(set(flow["on"]), {"workflow_dispatch", "pull_request"}, "never a tag")
        self.assertIn("tools/build_desktop.py", flow["on"]["pull_request"]["paths"])
        self.assertEqual(flow["permissions"], {"contents": "read"})
        job = flow["jobs"]["macos"]
        self.assertTrue(job["runs-on"].startswith("macos"))
        commands = self.commands(job)
        self.assertIn("tools/build_desktop.py", commands)
        self.assertIn('open "$app"', commands, "opened as a tester would")
        kept = [step["with"]["path"] for step in job["steps"] if "upload" in step.get("uses", "")]
        self.assertIn("dist/*.dmg", kept)

    def test_the_artifact_actions_run_on_node_24(self) -> None:
        # Older versions run on Node 20, which GitHub is retiring; download v8 also fails a
        # run whose files don't match their checksums, instead of only warning.
        oldest = {"actions/upload-artifact": 7, "actions/download-artifact": 8}
        text = (WORKFLOWS / "release.yml").read_text(encoding="utf-8")
        for action, version in re.findall(r"uses: (actions/\w+-artifact)@v(\d+)", text):
            with self.subTest(action):
                self.assertGreaterEqual(int(version), oldest[action])

    def test_secrets_only_reach_the_android_job(self) -> None:
        for name in ("checks.yml", "release.yml", "android-downloads.yml", "mac.yml"):
            text = (WORKFLOWS / name).read_text(encoding="utf-8")
            flow = self.load(name)
            for job_name, job in flow["jobs"].items():
                if job_name != "android":
                    with self.subTest(name, job=job_name):
                        self.assertNotIn("secrets.", yaml.safe_dump(job))
            if name != "release.yml":
                self.assertNotIn("secrets.", text)


if __name__ == "__main__":
    unittest.main()
