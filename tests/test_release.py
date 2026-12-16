"""What a release needs: one version everywhere, the licence, the icons and About's words."""

from __future__ import annotations

import os
import sys
import tomllib
import unittest
from importlib import resources
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.domain import about

ROOT = Path(__file__).resolve().parent.parent


def project_version(path: Path) -> str:
    with path.open("rb") as stream:
        return str(tomllib.load(stream)["project"]["version"])


class ReleaseTests(unittest.TestCase):
    def test_one_version_everywhere(self) -> None:
        self.assertEqual(project_version(ROOT / "pyproject.toml"), about.VERSION)
        self.assertEqual(project_version(ROOT / "mobile" / "pyproject.toml"), about.VERSION)

    def test_the_licence_and_icons_are_there(self) -> None:
        self.assertIn("End-User Licence", (ROOT / "LICENSE").read_text(encoding="utf-8"))
        licence = (ROOT / "LICENSE").read_text(encoding="utf-8")
        self.assertIn(about.MAKER, licence)
        self.assertIn(f"ABN {about.ABN}", licence, "the seller, as About names it")
        icon = resources.files("numbergoup").joinpath("data", "icon.png").read_bytes()
        self.assertTrue(icon.startswith(b"\x89PNG"))
        for name in ("numbergoup.ico", "play-store-512.png"):
            self.assertTrue((ROOT / "packaging" / "icons" / name).is_file(), name)
        self.assertTrue((ROOT / "mobile" / "src" / "assets" / "icon.png").is_file())

    def test_what_about_says(self) -> None:
        self.assertEqual(about.title_text(), f"Number Go Up {about.VERSION}")
        lines = about.about_lines()
        self.assertTrue(any("All rights reserved" in line for line in lines))
        self.assertTrue(any(about.PRIVACY_URL in line for line in lines))
        self.assertTrue((ROOT / "docs" / "privacy.md").is_file())


if __name__ == "__main__":
    unittest.main()
