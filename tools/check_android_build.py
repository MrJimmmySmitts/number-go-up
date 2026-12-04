"""Check an Android build against the Play Store's rules: ``python tools/check_android_build.py``.

    python tools/check_android_build.py                         # the newest APK or AAB in mobile/build
    python tools/check_android_build.py mobile/build/aab/numbergoup.aab

Play refuses (or warns about) builds whose native libraries won't load on phones
with 16 KB memory pages (required for new apps and updates since November 2025).
This reads every ``.so`` in the APK or AAB and checks its ELF LOAD segments are
aligned to at least 16 KB. 32-bit libraries (armeabi-v7a) are exempt. Exits 0 when
all is well.
"""

import struct
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = 16 * 1024
PT_LOAD = 1
ELF_MAGIC = b"\x7fELF"
EXEMPT_ABIS = {"armeabi-v7a", "x86"}  # 32-bit: the rule is for 64-bit libraries


def load_alignments(data: bytes) -> list[int]:
    """Return the alignment of each LOAD segment in an ELF file (empty if not 64-bit ELF)."""
    if not data.startswith(ELF_MAGIC) or data[4] != 2:  # ELFCLASS64 only
        return []
    endian = "<" if data[5] == 1 else ">"
    phoff = struct.unpack_from(endian + "Q", data, 0x20)[0]
    phentsize, phnum = struct.unpack_from(endian + "HH", data, 0x36)
    found = []
    for index in range(phnum):
        start = phoff + index * phentsize
        kind = struct.unpack_from(endian + "I", data, start)[0]
        if kind == PT_LOAD:
            found.append(struct.unpack_from(endian + "Q", data, start + 0x30)[0])
    return found


def abi_of(name: str) -> str:
    """Return the ABI folder a library sits in: ``lib/arm64-v8a/x.so`` gives ``arm64-v8a``."""
    parts = name.split("/")
    return parts[parts.index("lib") + 1] if "lib" in parts[:-1] else ""


def problems(build: Path) -> tuple[list[str], int]:
    """Return the badly aligned libraries in ``build`` and how many libraries were checked."""
    bad, checked = [], 0
    with zipfile.ZipFile(build) as archive:
        for name in archive.namelist():
            if not name.endswith(".so") or abi_of(name) in EXEMPT_ABIS:
                continue
            alignments = load_alignments(archive.read(name))
            if not alignments:
                continue
            checked += 1
            smallest = min(alignments)
            if smallest < PAGE:
                bad.append(f"{name}: LOAD aligned to {smallest} bytes, needs {PAGE}")
    return bad, checked


def newest_build() -> Path | None:
    """Return the most recently built APK or AAB under mobile/build."""
    builds = [*ROOT.glob("mobile/build/apk/*.apk"), *ROOT.glob("mobile/build/aab/*.aab")]
    return max(builds, key=lambda path: path.stat().st_mtime) if builds else None


def main(arguments: list[str]) -> int:
    build = Path(arguments[0]) if arguments else newest_build()
    if build is None or not build.is_file():
        print("No APK or AAB to check; build one with tools/build_android.py.", file=sys.stderr)
        return 2
    bad, checked = problems(build)
    for line in bad:
        print(line, file=sys.stderr)
    if bad:
        print(f"{len(bad)} of {checked} native libraries aren't 16 KB aligned.", file=sys.stderr)
        return 1
    print(f"{build.name}: all {checked} 64-bit native libraries are 16 KB aligned.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
