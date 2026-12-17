"""Build the iPhone app, unsigned, on a Mac: the same phone app as Android's, for iOS.

    python tools/build_ios.py simulator  # for Xcode's iPhone simulator
    python tools/build_ios.py device     # an unsigned .ipa for a real iPhone

It copies the core and its libraries into mobile/src as the Android build does
(``build_android.copy_core``), then runs ``flet build``. Flet needs macOS with
Xcode 15 or later and CocoaPods; GitHub's Mac runners have them (the
``iPhone proof build`` workflow, ``.github/workflows/ios.yml``).

Nothing is signed: that needs the Apple Developer Program, which is put off for
now. So, in ``dist/``:

- ``simulator``: ``NumberGoUp-<version>-ios-simulator.zip``, the app for the
  simulator (which runs unsigned apps).
- ``device``: ``NumberGoUp-<version>-ios-unsigned.ipa``. Flet builds an unsigned
  ``.xcarchive`` without signing; this packs the app in it as an ``.ipa``, for
  AltStore or SideStore to sign with a free Apple ID and install (each copy
  then runs for 7 days before it has to be refreshed).

Extra arguments are passed on to ``flet build``.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from build_android import MOBILE, ROOT, build_number, copy_core, project_version

DIST = ROOT / "dist"
TARGETS = {"simulator": "ios-simulator", "device": "ipa"}
"""This script's targets, and the ``flet build`` target each runs."""
DITTO = "/usr/bin/ditto"  # macOS's copier; it zips an app keeping its links and modes


def flet_command(target: str, version: str, extra: list[str]) -> list[str]:
    """Return the ``flet build`` command for ``target`` (``simulator`` or ``device``)."""
    return [
        "flet", "build", TARGETS[target], str(MOBILE), "--yes",
        "--build-version", version, "--build-number", str(build_number(version)),
        *extra,
    ]  # fmt: skip


def built_app(target: str) -> Path:
    """Return the app ``flet build`` made for ``target``: in the archive, for a device."""
    folder = MOBILE / "build" / TARGETS[target]
    pattern = "*.xcarchive/Products/Applications/*.app" if target == "device" else "**/*.app"
    found = sorted(folder.glob(pattern))
    if not found:
        raise SystemExit(f"No app was built in {folder}.")
    return found[0]


def zip_app(app: Path, target: Path, *, as_ipa: bool) -> None:
    """Zip ``app`` into ``target`` with ditto; an .ipa holds it in a ``Payload`` folder."""
    target.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        source = app
        if as_ipa:
            source = Path(folder) / "Payload"
            source.mkdir()
            shutil.copytree(app, source / app.name, symlinks=True)
        # The system's own copier, by its full path, on folders this build made.
        subprocess.run(  # noqa: S603 - a fixed system program, no shell, our own files
            [DITTO, "-c", "-k", "--sequesterRsrc", "--keepParent", str(source), str(target)],
            check=True,
        )


def main(arguments: list[str]) -> int:
    if sys.platform != "darwin":
        print("An iPhone app is built on a Mac (Xcode): run this on one.", file=sys.stderr)
        return 2
    targets = [a for a in arguments if a in TARGETS]
    if len(targets) != 1:
        print(f"Say which to build: {' or '.join(TARGETS)}.", file=sys.stderr)
        return 2
    target = targets[0]
    extra = [a for a in arguments if a not in TARGETS]
    version = project_version()
    copy_core()
    command = flet_command(target, version, extra)
    print(" ".join(command), "(unsigned)", flush=True)
    result = subprocess.call(command, cwd=MOBILE)  # noqa: S603 - flet, our own arguments
    if result != 0:
        return result
    DIST.mkdir(exist_ok=True)
    kind = "ios-unsigned.ipa" if target == "device" else "ios-simulator.zip"
    made = DIST / f"NumberGoUp-{version}-{kind}"
    zip_app(built_app(target), made, as_ipa=target == "device")
    print(f"Made {made} ({made.stat().st_size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
