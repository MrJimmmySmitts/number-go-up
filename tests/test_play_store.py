"""The Play Store pieces: the listing's limits, the feature graphic and the 16 KB check."""

from __future__ import annotations

import importlib.util
import io
import os
import struct
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import ModuleType
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")

ROOT = Path(__file__).resolve().parent.parent
PLAY = ROOT / "packaging" / "play"
LISTING = PLAY / "listing" / "en-US"
LIMITS = {"title.txt": 30, "short_description.txt": 80, "full_description.txt": 4000}


def load_tool(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check = load_tool("check_android_build")


def elf(*alignments: int, bits: int = 64) -> bytes:
    """Return a tiny little-endian ELF file with LOAD segments at these alignments."""
    header = bytearray(64)
    header[:4] = b"\x7fELF"
    header[4] = 2 if bits == 64 else 1
    header[5] = 1  # little-endian
    struct.pack_into("<Q", header, 0x20, 64)  # program headers start right after
    struct.pack_into("<HH", header, 0x36, 56, len(alignments) + 1)
    table = bytearray()
    for align in alignments:
        entry = bytearray(56)
        struct.pack_into("<I", entry, 0, 1)  # PT_LOAD
        struct.pack_into("<Q", entry, 0x30, align)
        table += entry
    other = bytearray(56)
    struct.pack_into("<I", other, 0, 6)  # PT_PHDR: not checked
    return bytes(header + table + other)


class ListingTests(unittest.TestCase):
    def test_the_text_fits_plays_limits(self) -> None:
        for name, limit in LIMITS.items():
            with self.subTest(name):
                text = (LISTING / name).read_text(encoding="utf-8").strip()
                self.assertTrue(text)
                self.assertLessEqual(len(text), limit)

    def test_the_title_and_short_description_make_no_price_or_ranking_claims(self) -> None:
        for name in ("title.txt", "short_description.txt"):
            text = (LISTING / name).read_text(encoding="utf-8").casefold()
            for word in ("free", "best", "#1", "top ", "no ads"):
                self.assertNotIn(word, text, name)

    def test_the_listing_says_what_the_phone_lacks_and_collects(self) -> None:
        text = (LISTING / "full_description.txt").read_text(encoding="utf-8")
        self.assertIn("doesn't have boards, notes, challenges", text)
        self.assertIn("collects nothing", text)
        self.assertNotIn("open source", text)

    def test_the_feature_graphic_is_the_size_play_wants(self) -> None:
        data = (PLAY / "feature-graphic.png").read_bytes()
        self.assertTrue(data.startswith(b"\x89PNG"))
        width, height = struct.unpack(">II", data[16:24])
        self.assertEqual((width, height), (1024, 500))
        icon = (ROOT / "packaging" / "icons" / "play-store-512.png").read_bytes()
        self.assertEqual(struct.unpack(">II", icon[16:24]), (512, 512))


class SixteenKilobyteTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.build = Path(self._dir.name) / "app.aab"

    def write(self, files: dict[str, bytes]) -> None:
        with zipfile.ZipFile(self.build, "w") as archive:
            for name, data in files.items():
                archive.writestr(name, data)

    def test_load_alignments_are_read_from_elf_headers(self) -> None:
        self.assertEqual(check.load_alignments(elf(16384, 65536)), [16384, 65536])
        self.assertEqual(check.load_alignments(elf(4096, bits=32)), [], "32-bit isn't read")
        self.assertEqual(check.load_alignments(b"not an elf"), [])
        self.assertEqual(check.abi_of("base/lib/arm64-v8a/libpython.so"), "arm64-v8a")
        self.assertEqual(check.abi_of("assets/x.so"), "")

    def test_a_4kb_aligned_64_bit_library_is_reported(self) -> None:
        self.write(
            {
                "base/lib/arm64-v8a/libgood.so": elf(16384, 16384),
                "base/lib/arm64-v8a/libbad.so": elf(16384, 4096),
                "base/lib/armeabi-v7a/libold.so": elf(4096),  # 32-bit ABIs are exempt
                "base/lib/x86_64/libdata.so": b"not really a library",
                "base/res/raw/notes.txt": b"",
            }
        )
        bad, checked = check.problems(self.build)
        self.assertEqual(checked, 2)
        self.assertEqual(len(bad), 1)
        self.assertIn("libbad.so: LOAD aligned to 4096 bytes", bad[0])
        with mock.patch("sys.stderr", io.StringIO()) as shown:
            self.assertEqual(check.main([str(self.build)]), 1)
        self.assertIn("1 of 2 native libraries", shown.getvalue())

    def test_a_good_build_passes_and_a_missing_one_is_explained(self) -> None:
        self.write({"lib/arm64-v8a/libgood.so": elf(65536)})
        with mock.patch("sys.stdout", io.StringIO()) as shown:
            self.assertEqual(check.main([str(self.build)]), 0)
        self.assertIn("all 1 64-bit native libraries", shown.getvalue())
        with mock.patch("sys.stderr", io.StringIO()) as shown:
            self.assertEqual(check.main([str(self.build.with_name("none.aab"))]), 2)
        self.assertIn("No APK or AAB", shown.getvalue())


if __name__ == "__main__":
    unittest.main()
