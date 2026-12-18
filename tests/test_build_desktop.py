"""The desktop build script's names, tool finding and packaging files (nothing is built)."""

from __future__ import annotations

import importlib.util
import os
import re
import stat
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock
from xml.etree import ElementTree

os.environ.setdefault("NUMBERGOUP_SILENT", "1")

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "tools" / "build_desktop.py"
_spec = importlib.util.spec_from_file_location("build_desktop", SCRIPT)
assert _spec is not None and _spec.loader is not None
build = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build)


class NamingTests(unittest.TestCase):
    def test_systems_and_cpu_types(self) -> None:
        self.assertEqual(build.system_name("win32"), "windows")
        self.assertEqual(build.system_name("linux"), "linux")
        self.assertEqual(build.system_name("darwin"), "macos")
        with self.assertRaises(SystemExit):
            build.system_name("freebsd14")
        self.assertEqual(build.arch_name("windows", "AMD64"), "x64")
        self.assertEqual(build.arch_name("linux", "x86_64"), "x86_64")
        self.assertEqual(build.arch_name("linux", "aarch64"), "arm64")
        self.assertEqual(build.arch_name("windows", "ARM64"), "arm64")
        self.assertEqual(build.arch_name("linux", "riscv64"), "riscv64")
        self.assertEqual(build.arch_name("macos", "arm64"), "arm64")
        self.assertEqual(build.arch_name("macos", "x86_64"), "x86_64")

    def test_file_names_and_where_the_program_is(self) -> None:
        stem = build.file_stem("0.3.0", "linux", "x86_64")
        self.assertEqual(stem, "NumberGoUp-0.3.0-linux-x86_64")
        self.assertRegex(build.project_version(), r"^\d+\.\d+\.\d+$")
        self.assertEqual(build.executable("windows").name, "NumberGoUp.exe")
        self.assertEqual(build.executable("linux").name, "NumberGoUp")
        mac = build.executable("macos")
        self.assertEqual(mac.relative_to(build.BUNDLES).parts,
                         ("Number Go Up.app", "Contents", "MacOS", "NumberGoUp"))  # fmt: skip
        mac_stem = build.file_stem("0.3.0", "macos", "arm64")
        self.assertEqual(mac_stem, "NumberGoUp-0.3.0-macos-arm64")


class ToolTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.folder = Path(self._dir.name)
        patcher = mock.patch.object(build.shutil, "which", return_value=None)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_inno_setup_is_found_where_it_installs(self) -> None:
        self.assertIsNone(build.find_iscc({"ProgramFiles(x86)": str(self.folder)}))
        self.assertIn("winget install JRSoftware.InnoSetup", build.missing_tool("windows", {}))
        iscc = self.folder / "Programs" / "Inno Setup 6" / "ISCC.exe"
        iscc.parent.mkdir(parents=True)
        iscc.write_bytes(b"")
        self.assertEqual(build.find_iscc({"LOCALAPPDATA": str(self.folder)}), iscc)
        self.assertEqual(build.missing_tool("windows", {"LOCALAPPDATA": str(self.folder)}), "")

    def test_appimagetool_comes_from_the_setting_or_path(self) -> None:
        self.assertIn("appimagetool", build.missing_tool("linux", {}))
        tool = self.folder / "appimagetool"
        self.assertIsNone(build.find_appimagetool({"APPIMAGETOOL": str(tool)}))
        tool.write_bytes(b"")
        self.assertEqual(build.find_appimagetool({"APPIMAGETOOL": str(tool)}), tool)
        with mock.patch.object(build.shutil, "which", return_value="/usr/bin/appimagetool"):
            self.assertEqual(build.missing_tool("linux", {}), "")

    def test_archives_keep_one_top_folder(self) -> None:
        bundle = self.folder / "NumberGoUp"
        (bundle / "_internal").mkdir(parents=True)
        (bundle / "NumberGoUp").write_text("program")
        (bundle / "_internal" / "lib.so").write_text("library")
        build.zip_folder(bundle, self.folder / "out.zip")
        with zipfile.ZipFile(self.folder / "out.zip") as archive:
            self.assertIn("NumberGoUp/_internal/lib.so", archive.namelist())
        build.tar_folder(bundle, self.folder / "out.tar.gz")
        with tarfile.open(self.folder / "out.tar.gz") as archive:
            self.assertIn("NumberGoUp/NumberGoUp", archive.getnames())

    def test_an_appdir_has_its_launcher_desktop_file_and_icon(self) -> None:
        bundles = self.folder / "bundle"
        (bundles / "NumberGoUp").mkdir(parents=True)
        (bundles / "NumberGoUp" / "NumberGoUp").write_text("program")
        appdir = self.folder / "NumberGoUp.AppDir"
        with mock.patch.object(build, "BUNDLES", bundles):
            build.make_appdir(appdir)
        self.assertTrue((appdir / "usr" / "bin" / "NumberGoUp").is_file())
        for name in ("AppRun", f"{build.APP_ID}.desktop", "numbergoup.png", ".DirIcon"):
            self.assertTrue((appdir / name).is_file(), name)
        for name in (
            f"applications/{build.APP_ID}.desktop",
            f"metainfo/{build.APP_ID}.appdata.xml",
            "icons/hicolor/256x256/apps/numbergoup.png",
        ):
            self.assertTrue((appdir / "usr" / "share" / name).is_file(), name)
        if os.name == "posix":
            self.assertTrue((appdir / "AppRun").stat().st_mode & stat.S_IXUSR)


class PackagingFileTests(unittest.TestCase):
    def test_the_appstream_metadata_names_the_desktop_file_and_icon(self) -> None:
        linux = ROOT / "packaging" / "linux"
        component = ElementTree.parse(linux / f"{build.APP_ID}.appdata.xml").getroot()
        self.assertEqual(component.findtext("id"), "au.com.alloworld.numbergoup")
        self.assertEqual(component.findtext("launchable"), f"{build.APP_ID}.desktop")
        desktop = (linux / "numbergoup.desktop").read_text(encoding="utf-8").splitlines()
        self.assertIn(f"Icon={component.findtext('icon')}", desktop)
        self.assertEqual(component.findtext("metadata_license"), "CC0-1.0")

    def test_the_installer_script_installs_per_user_with_a_fixed_id(self) -> None:
        text = (ROOT / "packaging" / "windows" / "numbergoup.iss").read_text(encoding="utf-8")
        self.assertIn("PrivilegesRequired=lowest", text)
        self.assertIn("OutputBaseFilename=NumberGoUp-{#AppVersion}-setup", text)
        self.assertRegex(text, r"AppId=\{\{[0-9A-F-]{36}\}")
        self.assertIn("AlloWorld.NumberGoUp", text)  # the taskbar groups it with its windows
        self.assertIn("desktopicon", text)

    def test_the_linux_files_name_the_program_and_icon(self) -> None:
        desktop = (ROOT / "packaging" / "linux" / "numbergoup.desktop").read_text(encoding="utf-8")
        self.assertIn("Exec=NumberGoUp", desktop)
        self.assertIn("Icon=numbergoup", desktop)
        app_run = (ROOT / "packaging" / "linux" / "AppRun").read_text(encoding="utf-8")
        self.assertTrue(app_run.startswith("#!/bin/sh"))
        self.assertIn("usr/bin/NumberGoUp", app_run)

    def test_the_spec_bundles_the_data_and_leaves_the_phone_out(self) -> None:
        text = (ROOT / "packaging" / "numbergoup.spec").read_text(encoding="utf-8")
        self.assertIn('"numbergoup/data"', text)
        self.assertIn('"numbergoup.ui_mobile"', text)
        self.assertTrue(re.search(r"console=False", text))

    def test_only_a_mac_makes_an_app_and_it_says_why_it_uses_the_network(self) -> None:
        text = (ROOT / "packaging" / "numbergoup.spec").read_text(encoding="utf-8")
        self.assertIn('if sys.platform == "darwin":\n    BUNDLE(', text, "only on macOS")
        self.assertIn('"com.alloworld.numbergoup"', text)
        self.assertIn('f"{APP_NAME}.app"', text)
        self.assertIn('"NSLocalNetworkUsageDescription"', text, "macOS 15 asks before syncing")
        self.assertTrue((ROOT / "packaging" / "icons" / "numbergoup.icns").is_file())

    def test_a_mac_needs_hdiutil_for_its_disk_image(self) -> None:
        with mock.patch.object(build.shutil, "which", return_value=None):
            self.assertIn("hdiutil", build.missing_tool("macos", {}))
        with mock.patch.object(build.shutil, "which", return_value="/usr/bin/hdiutil"):
            self.assertEqual(build.missing_tool("macos", {}), "")

    @unittest.skipIf(os.name == "nt", "symbolic links need Developer Mode on Windows")
    def test_the_disk_image_holds_the_app_and_a_link_to_applications(self) -> None:
        with tempfile.TemporaryDirectory() as made, tempfile.TemporaryDirectory() as shown:
            app = Path(made) / "Number Go Up.app"
            (app / "Contents" / "MacOS").mkdir(parents=True)
            (app / "Contents" / "MacOS" / "NumberGoUp").write_text("#!/bin/sh\n")
            with mock.patch.object(build, "mac_app", return_value=app):
                build.make_dmg_folder(Path(shown))
            program = Path(shown) / app.name / "Contents" / "MacOS" / "NumberGoUp"
            self.assertTrue(program.is_file())
            link = Path(shown) / "Applications"
            self.assertTrue(link.is_symlink())
            self.assertEqual(os.readlink(link), "/Applications")


if __name__ == "__main__":
    unittest.main()
