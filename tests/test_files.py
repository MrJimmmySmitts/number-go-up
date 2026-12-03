"""Tests for where data lives (desktop and phone) and writing files safely."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.storage import files
from numbergoup.ui_mobile import paths


class DataFolderTests(unittest.TestCase):
    def test_the_override_wins(self) -> None:
        with mock.patch.dict(os.environ, {"NUMBERGOUP_DATA_DIR": "/somewhere/else"}):
            self.assertEqual(files.default_data_dir(), Path("/somewhere/else"))

    def test_each_platform_has_its_usual_folder(self) -> None:
        home = Path("/home/jim")
        with (
            mock.patch.dict(os.environ, {"APPDATA": "/appdata", "XDG_DATA_HOME": ""}),
            mock.patch.object(files.Path, "home", return_value=home),
        ):
            for platform, expected in (
                ("win32", Path("/appdata") / "NumberGoUp"),
                ("darwin", home / "Library" / "Application Support" / "NumberGoUp"),
                ("linux", home / ".local" / "share" / "numbergoup"),
            ):
                with self.subTest(platform), mock.patch.object(files.sys, "platform", platform):
                    self.assertEqual(files.platform_data_dir("NumberGoUp"), expected)

    def test_windows_without_appdata_and_linux_with_xdg(self) -> None:
        home = Path("/home/jim")
        with (
            mock.patch.dict(os.environ, {"APPDATA": "", "XDG_DATA_HOME": "/xdg"}),
            mock.patch.object(files.Path, "home", return_value=home),
        ):
            with mock.patch.object(files.sys, "platform", "win32"):
                self.assertEqual(files.platform_data_dir("NumberGoUp"), home / "NumberGoUp")
            with mock.patch.object(files.sys, "platform", "linux"):
                self.assertEqual(files.platform_data_dir("NumberGoUp"), Path("/xdg/numbergoup"))

    def test_with_no_override_the_platform_folder_is_used(self) -> None:
        with (
            mock.patch.dict(os.environ, {"NUMBERGOUP_DATA_DIR": ""}),
            mock.patch.object(files, "platform_data_dir", return_value=Path("/p")) as chosen,
        ):
            self.assertEqual(files.default_data_dir(), Path("/p"))
        chosen.assert_called_once_with("NumberGoUp")


class WriteTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.path = Path(self._dir.name) / "data.bin"

    def test_replaces_the_file_and_leaves_no_temporary(self) -> None:
        self.path.write_bytes(b"old")
        files.write_atomically(self.path, b"new")
        self.assertEqual(self.path.read_bytes(), b"new")
        self.assertEqual(sorted(p.name for p in self.path.parent.iterdir()), ["data.bin"])

    def test_a_briefly_locked_file_is_retried(self) -> None:
        real_replace = os.replace
        refusals = iter([PermissionError("scanner"), PermissionError("indexer")])

        def replace(source: Path, target: Path) -> None:
            error = next(refusals, None)
            if error is not None:
                raise error
            real_replace(source, target)

        with (
            mock.patch.object(files.os, "replace", side_effect=replace),
            mock.patch.object(files.time, "sleep") as slept,
        ):
            files.write_atomically(self.path, b"saved")
        self.assertEqual(self.path.read_bytes(), b"saved")
        self.assertEqual(slept.call_count, 2)

    def test_a_file_that_stays_locked_raises(self) -> None:
        with (
            mock.patch.object(files.os, "replace", side_effect=PermissionError("locked")),
            mock.patch.object(files.time, "sleep") as slept,
            self.assertRaises(PermissionError),
        ):
            files.write_atomically(self.path, b"lost")
        self.assertEqual(slept.call_count, 4)

    def test_permissions_are_tightened_only_on_posix(self) -> None:
        folder = Path(self._dir.name)
        with (
            mock.patch.object(files.os, "name", "posix"),
            mock.patch.object(Path, "chmod") as chmod,
        ):
            files.restrict_permissions(folder)
            self.path.write_bytes(b"x")
            files.restrict_permissions(self.path)
        self.assertEqual([call.args[0] for call in chmod.call_args_list], [0o700, 0o600])
        with (
            mock.patch.object(files.os, "name", "nt"),
            mock.patch.object(Path, "chmod") as chmod,
        ):
            files.restrict_permissions(self.path)
        chmod.assert_not_called()

    def test_a_refused_chmod_is_ignored(self) -> None:
        self.path.write_bytes(b"x")
        with (
            mock.patch.object(files.os, "name", "posix"),
            mock.patch.object(Path, "chmod", side_effect=OSError("not allowed")),
        ):
            files.restrict_permissions(self.path)  # no error


class PhoneFolderTests(unittest.TestCase):
    def test_override_then_the_phone_storage_then_a_temporary_folder(self) -> None:
        clear = {paths.OVERRIDE_VARIABLE: "", paths.PHONE_STORAGE_VARIABLE: ""}
        with mock.patch.dict(os.environ, {**clear, paths.OVERRIDE_VARIABLE: "/mine"}):
            self.assertEqual(paths.phone_data_dir(), Path("/mine"))
        with mock.patch.dict(os.environ, {**clear, paths.PHONE_STORAGE_VARIABLE: "/app"}):
            self.assertEqual(paths.phone_data_dir(), Path("/app") / "NumberGoUp")
        with mock.patch.dict(os.environ, clear):
            self.assertEqual(
                paths.phone_data_dir(), Path(tempfile.gettempdir()) / "numbergoup-phone"
            )


if __name__ == "__main__":
    unittest.main()
