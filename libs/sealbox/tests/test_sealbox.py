"""Tests for sealbox: sealing, recovery codes and key files."""

from __future__ import annotations

import json
import unittest
from typing import Any

from sealbox.keys import KeyFile, ScryptCost, new_recovery_code, normalise_recovery_code
from sealbox.seal import DecryptionError, Format, Sealer, seal, unseal

TEST = Format(name="Test", magic=b"TST", recovery_info=b"test recovery key v1")
OTHER = Format(name="Other", magic=b"OTH", recovery_info=b"other recovery key v1")
CHEAP = ScryptCost(n=2**10)
KEY = bytes(range(32))
OTHER_KEY = bytes(range(1, 33))


class SealTests(unittest.TestCase):
    def test_seal_round_trip_and_failures(self) -> None:
        blob = seal(KEY, b"hello", b"data:a", TEST)
        self.assertEqual(unseal(KEY, blob, b"data:a", TEST), b"hello")
        self.assertNotIn(b"hello", blob)
        self.assertNotEqual(blob, seal(KEY, b"hello", b"data:a", TEST), "nonces must differ")
        with self.assertRaises(DecryptionError):
            unseal(OTHER_KEY, blob, b"data:a", TEST)
        with self.assertRaises(DecryptionError):
            unseal(KEY, blob, b"data:b", TEST)
        tampered = bytearray(blob)
        tampered[-1] ^= 1
        with self.assertRaises(DecryptionError):
            unseal(KEY, bytes(tampered), b"data:a", TEST)
        with self.assertRaises(DecryptionError):
            unseal(KEY, b"SQLite format 3\x00" + blob, b"data:a", TEST)

    def test_recovery_codes(self) -> None:
        code = new_recovery_code()
        self.assertRegex(code, r"^([A-Z2-7]{4}-){7}[A-Z2-7]{4}$")
        self.assertNotEqual(code, new_recovery_code())
        messy = "  " + code.lower().replace("-", " ") + " "
        self.assertEqual(normalise_recovery_code(messy), code.replace("-", ""))
        self.assertEqual(normalise_recovery_code("0" + "A" * 31), "O" + "A" * 31)
        for bad in ["", "ABCD", "A" * 33, "9" * 32]:
            with self.assertRaises(ValueError):
                normalise_recovery_code(bad)

    def test_key_file_unlocks_with_password_or_recovery_code(self) -> None:
        keys, data_key, code = KeyFile.create("abc", "correct horse", CHEAP, TEST)
        again = KeyFile.from_json(keys.to_json(), TEST)
        self.assertEqual(again.open_with_password("correct horse"), data_key)
        self.assertEqual(again.open_with_recovery(code), data_key)
        self.assertEqual(again.open_with_recovery(code.lower()), data_key)
        with self.assertRaises(DecryptionError):
            again.open_with_password("correct horsf")
        with self.assertRaises(DecryptionError):
            again.open_with_recovery(new_recovery_code())
        changed = again.with_password(data_key, "battery staple")
        self.assertEqual(changed.open_with_password("battery staple"), data_key)
        with self.assertRaises(DecryptionError):
            changed.open_with_password("correct horse")
        self.assertEqual(changed.open_with_recovery(code), data_key)

    def test_key_file_is_bound_to_its_profile(self) -> None:
        keys, _, _ = KeyFile.create("abc", "correct horse", CHEAP, TEST)
        raw = json.loads(keys.to_json())
        raw["profile"] = "xyz"
        with self.assertRaises(DecryptionError):
            KeyFile.from_json(json.dumps(raw), TEST).open_with_password("correct horse")

    def test_damaged_or_hostile_key_files_are_rejected(self) -> None:
        keys, _, _ = KeyFile.create("abc", "correct horse", CHEAP, TEST)
        raw = json.loads(keys.to_json())
        changes: list[dict[str, Any]] = [
            {"kdf": {"name": "scrypt", "n": 2**30, "r": 8, "p": 1}},
            {"kdf": {"name": "scrypt", "n": 1000, "r": 8, "p": 1}},
            {"kdf": {"name": "argon2", "n": 2**10, "r": 8, "p": 1}},
            {"format": 99},
            {"password_key": "not base64!"},
        ]
        for change in changes:
            with self.subTest(change=change), self.assertRaises(ValueError):
                KeyFile.from_json(json.dumps({**raw, **change}), TEST)
        with self.assertRaises(ValueError):
            KeyFile.from_json("{", TEST)


class FormatTests(unittest.TestCase):
    def test_a_blob_opens_only_in_its_own_format(self) -> None:
        blob = seal(KEY, b"hello", b"data:a", TEST)
        self.assertTrue(blob.startswith(TEST.magic))
        with self.assertRaisesRegex(DecryptionError, "isn't a Other encrypted file"):
            unseal(KEY, blob, b"data:a", OTHER)

    def test_a_sealer_keeps_its_key_and_derives_others(self) -> None:
        sealer = Sealer(KEY, b"data:a", TEST)
        self.assertEqual(sealer.unseal(sealer.seal(b"hi")), b"hi")
        self.assertNotEqual(sealer.derive(b"salt", b"one"), sealer.derive(b"salt", b"two"))
        with self.assertRaises(ValueError):
            Sealer(b"short", b"data:a", TEST)


if __name__ == "__main__":
    unittest.main()
