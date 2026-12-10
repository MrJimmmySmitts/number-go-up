"""Tests for tools/licence_keys.py: the signing key, batches of keys and their ledger."""

from __future__ import annotations

import csv
import importlib.util
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from types import ModuleType

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.licensing import FULL, check_key

ROOT = Path(__file__).resolve().parent.parent
PASSWORD = "a long signing password"
TODAY = date(2026, 12, 10)


def load_tool() -> ModuleType:
    path = ROOT / "tools" / "licence_keys.py"
    spec = importlib.util.spec_from_file_location("licence_keys", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class LicenceKeysToolTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tool = load_tool()
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.folder = Path(self._dir.name)
        self.signing = self.folder / "signing.pem"
        self.public_file = self.folder / "public.key"

    def make_signing_key(self) -> bytes:
        public: bytes = self.tool.make_signing_key(self.signing, self.public_file, PASSWORD)
        return public

    def test_the_signing_key_is_locked_and_its_public_half_written(self) -> None:
        public = self.make_signing_key()
        self.assertEqual(self.public_file.read_text(encoding="ascii").strip(), public.hex())
        self.assertIn(b"ENCRYPTED PRIVATE KEY", self.signing.read_bytes())

    def test_the_signing_key_is_never_replaced_or_weak_or_in_the_repository(self) -> None:
        self.make_signing_key()
        cases = [
            (self.signing, PASSWORD, "there already"),
            (self.folder / "other.pem", "short", "at least"),
            (ROOT / "signing.pem", PASSWORD, "inside the repository"),
        ]
        for target, password, reason in cases:
            with self.subTest(reason=reason), self.assertRaisesRegex(self.tool.ToolError, reason):
                self.tool.make_signing_key(target, self.public_file, password)
        self.assertFalse((ROOT / "signing.pem").exists())

    def test_batches_of_keys_open_in_the_app_and_serials_go_on(self) -> None:
        public = self.make_signing_key()
        first = self.tool.make_keys(self.signing, PASSWORD, 3, self.folder, today=TODAY)
        second = self.tool.make_keys(self.signing, PASSWORD, 2, self.folder, today=TODAY)
        self.assertEqual(first.name, "numbergoup-licence-keys-1-3.txt")
        self.assertEqual(second.name, "numbergoup-licence-keys-4-5.txt")
        keys = [*first.read_text(encoding="ascii").split(), *second.read_text().split()]
        licences = [check_key(key, public) for key in keys]
        self.assertEqual([licence.serial for licence in licences], [1, 2, 3, 4, 5])
        self.assertTrue(all(licence.edition == FULL for licence in licences))
        with (self.folder / "numbergoup-licence-ledger.csv").open(newline="") as rows:
            ledger = list(csv.DictReader(rows))
        self.assertEqual([row["serial"] for row in ledger], ["1", "2", "3", "4", "5"])
        self.assertEqual(ledger[3]["file"], second.name)

    def test_making_keys_is_refused_with_a_reason(self) -> None:
        self.make_signing_key()
        cases = [
            (self.signing, "wrong password", 3, self.folder, "password is wrong"),
            (self.signing, PASSWORD, 0, self.folder, "from 1 to"),
            (self.signing, PASSWORD, 10**6, self.folder, "from 1 to"),
            (self.folder / "missing.pem", PASSWORD, 3, self.folder, "no signing key"),
            (self.signing, PASSWORD, 3, ROOT, "inside the repository"),
        ]
        for signing, password, count, folder, reason in cases:
            with self.subTest(reason=reason), self.assertRaisesRegex(self.tool.ToolError, reason):
                self.tool.make_keys(signing, password, count, folder, today=TODAY)


if __name__ == "__main__":
    unittest.main()
