"""Build the Android app: copy the core into mobile/src, then run ``flet build apk``.

    python tools/build_android.py            # all phone CPU types
    python tools/build_android.py x86_64     # just the emulator's, quicker

The APK lands in mobile/build/apk. The desktop UI (ui_qt) isn't copied; the phone
never uses it. Extra arguments are passed on to ``flet build``.
"""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MOBILE = ROOT / "mobile"
BUNDLED = MOBILE / "src" / "numbergoup"
LEFT_OUT = shutil.ignore_patterns("__pycache__", "*.pyc", "ui_qt")
ARCHES = {"arm64-v8a", "armeabi-v7a", "x86_64"}


def copy_core() -> None:
    if BUNDLED.exists():
        shutil.rmtree(BUNDLED)
    shutil.copytree(ROOT / "numbergoup", BUNDLED, ignore=LEFT_OUT)


def main(arguments: list[str]) -> int:
    arches = [a for a in arguments if a in ARCHES]
    extra = [a for a in arguments if a not in ARCHES]
    copy_core()
    command = ["flet", "build", "apk", str(MOBILE), "--yes", *extra]
    if arches:
        command += ["--arch", *arches]
    print(" ".join(command), flush=True)
    return subprocess.call(command, cwd=MOBILE)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
