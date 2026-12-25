"""Build the Android app: copy the core and its libraries into mobile/src, then ``flet build apk``.

    python tools/build_android.py                     # all phone CPU types, debug-signed
    python tools/build_android.py x86_64              # just the emulator's, quicker
    python tools/build_android.py --release arm64-v8a # signed with your own key
    python tools/build_android.py --release --aab     # the bundle for the Play Store

The APK lands in mobile/build/apk; with ``--aab``, an Android App Bundle (what
the Play Store takes) lands in mobile/build/aab instead. The desktop UI (ui_qt) isn't copied; the phone
never uses it. Its version is the project's (pyproject.toml), with a build number
made from it, so a newer APK installs over an older one. Extra arguments are
passed on to ``flet build``.

Nothing is left running afterwards: Gradle builds without its daemon and Kotlin
compiles inside the build (:data:`NO_DAEMONS`), so no Java process stays behind for
hours, as both otherwise do.

``--release`` signs with your upload key instead of Flutter's debug key. Make the
key once and set where it is in environment variables (see
docs/install-android.md); this script never sees the passwords, Flet reads them
from the environment itself.

``--kits=FOLDER`` copies the libraries of alloworld-kits from that copy of it
(``FOLDER/arcadeshell/src/arcadeshell``, ...) instead of the installed ones, to try
a change to them on the phone before it's released: ``task phone KITS=FOLDER``.
Nothing is installed; the next build without it uses the released ones again.
"""

import importlib.util
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MOBILE = ROOT / "mobile"
BUNDLED = MOBILE / "src" / "numbergoup"
LEFT_OUT = shutil.ignore_patterns("__pycache__", "*.pyc", "ui_qt")
# The libraries the phone uses (from alloworld-kits, and the games of their own, wherever
# they're installed), each beside the core, less any Qt and the games' desktop apps. (Their
# phone screens come: the Greenhouse's is the app's.)
LIBRARIES = (
    "arcadekit", "sketchkit", "sealbox", "savekit", "recordkit", "arcadeshell", "theforge", "greenhouse",
    "magicallocks", "expeditions", "dungeondelve", "arcanesupplies", "princesstower", "menukit",
    "settingskit", "hudkit", "defensekit", "fortuneteller", "cardkit",
)  # fmt: skip
LIBRARY_LEFT_OUT = shutil.ignore_patterns("__pycache__", "*.pyc", "qt", "desktop")
ARCHES = {"arm64-v8a", "armeabi-v7a", "x86_64"}
RELEASE = "--release"
AAB = "--aab"
KITS_FLAG = "--kits="
# The libraries above that come from alloworld-kits (the rest are the games of their own).
KITS = (
    "arcadekit", "sketchkit", "sealbox", "savekit", "recordkit", "arcadeshell", "menukit",
    "settingskit", "hudkit", "defensekit", "cardkit",
)  # fmt: skip
OWN_FLAGS = {RELEASE, AAB}
SIGNING_SETTINGS = (
    "FLET_ANDROID_SIGNING_KEY_STORE",
    "FLET_ANDROID_SIGNING_KEY_ALIAS",
    "FLET_ANDROID_SIGNING_KEY_STORE_PASSWORD",
    "FLET_ANDROID_SIGNING_KEY_PASSWORD",
)
# Gradle reads these Java properties from GRADLE_OPTS: no daemon to linger once the build is
# done, and Kotlin compiling in the build's own process rather than a daemon of its own.
NO_DAEMONS = (
    "-Dorg.gradle.daemon=false",
    "-Dorg.gradle.project.kotlin.compiler.execution.strategy=in-process",
)


def build_environment(environ: dict[str, str]) -> dict[str, str]:
    """Return ``environ`` with :data:`NO_DAEMONS` added to any GRADLE_OPTS already set."""
    given = environ.get("GRADLE_OPTS", "").split()
    return {**environ, "GRADLE_OPTS": " ".join([*given, *NO_DAEMONS])}


def project_version() -> str:
    """Return the version in pyproject.toml, such as ``0.1.0``."""
    with (ROOT / "pyproject.toml").open("rb") as stream:
        return str(tomllib.load(stream)["project"]["version"])


def build_number(version: str) -> int:
    """Return Android's whole-number version for ``x.y.z``: it must grow with each release."""
    major, minor, patch = (int(part) for part in version.split(".")[:3])
    return major * 10000 + minor * 100 + patch


def signing_problem(environ: dict[str, str]) -> str:
    """Return what's missing for a release build ('' if nothing)."""
    missing = [name for name in SIGNING_SETTINGS if not environ.get(name)]
    if missing:
        return "Set " + ", ".join(missing) + " first (see docs/install-android.md)."
    if not Path(environ["FLET_ANDROID_SIGNING_KEY_STORE"]).is_file():
        return "FLET_ANDROID_SIGNING_KEY_STORE doesn't point at a keystore file."
    return ""


def library_sources(kits: Path | None = None) -> dict[str, Path]:
    """Return where each of :data:`LIBRARIES` is copied from.

    The installed packages, or for those of :data:`KITS`, ``kits`` (a copy of
    alloworld-kits) if given.
    """
    sources = {}
    for name in LIBRARIES:
        if kits is not None and name in KITS:
            source = kits / name / "src" / name
            if not source.is_dir():
                raise SystemExit(f"{source} isn't there: is {kits} a copy of alloworld-kits?")
        else:
            spec = importlib.util.find_spec(name)
            if spec is None or not spec.submodule_search_locations:
                raise SystemExit(f"{name} isn't installed: run task setup first.")
            source = Path(next(iter(spec.submodule_search_locations)))
        sources[name] = source
    return sources


def copy_core(kits: Path | None = None) -> None:
    """Copy the core, and the libraries (:func:`library_sources`), into mobile/src."""
    copies = [(ROOT / "numbergoup", BUNDLED, LEFT_OUT)]
    for name, source in library_sources(kits).items():
        copies.append((source, MOBILE / "src" / name, LIBRARY_LEFT_OUT))
    for source, target, left_out in copies:
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(source, target, ignore=left_out)


def main(arguments: list[str]) -> int:
    release = RELEASE in arguments
    target = "aab" if AAB in arguments else "apk"
    arches = [a for a in arguments if a in ARCHES]
    given = [a.removeprefix(KITS_FLAG) for a in arguments if a.startswith(KITS_FLAG)]
    kits = Path(given[-1]).resolve() if given else None
    extra = [
        a
        for a in arguments
        if a not in ARCHES and a not in OWN_FLAGS and not a.startswith(KITS_FLAG)
    ]
    if release:
        problem = signing_problem(dict(os.environ))
        if problem:
            print(problem, file=sys.stderr)
            return 2
    version = project_version()
    copy_core(kits)
    if kits is not None:
        print(f"With the libraries of alloworld-kits from {kits}, not a release.", flush=True)
    command = [
        "flet", "build", target, str(MOBILE), "--yes",
        "--build-version", version, "--build-number", str(build_number(version)),
        *extra,
    ]  # fmt: skip
    if arches:
        command += ["--arch", *arches]
    print(" ".join(command), "(release-signed)" if release else "(debug-signed)", flush=True)
    return subprocess.call(command, cwd=MOBILE, env=build_environment(dict(os.environ)))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
