"""Build the desktop app for the system this runs on: a PyInstaller bundle, then its installer.

    python tools/build_desktop.py                # bundle, smoke test, installer
    python tools/build_desktop.py --bundle-only  # bundle and smoke test, no installer

What lands in dist/ (the version comes from pyproject.toml):

- Windows: NumberGoUp-<version>-setup.exe (Inno Setup; its ISCC.exe on PATH or
  installed in the usual place) and NumberGoUp-<version>-windows-x64.zip.
- macOS: NumberGoUp-<version>-macos-<arch>.dmg holding "Number Go Up.app". Set
  NUMBERGOUP_TARGET_ARCH=universal2 for Intel and Apple Silicon in one (it needs a
  universal2 Python).
- Linux: NumberGoUp-<version>-linux-<arch>.AppImage (appimagetool on PATH, or the
  APPIMAGETOOL environment variable naming it) and a .tar.gz of the same folder.

Before packaging, the bundle runs its own smoke test (``--smoke-test``): it makes
a throwaway profile, opens the main window off screen and closes it. A bundle
that fails it isn't packaged.
"""

import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGING = ROOT / "packaging"
SPEC = PACKAGING / "numbergoup.spec"
DIST = ROOT / "dist"
BUNDLES = DIST / "bundle"
WORK = ROOT / "build" / "pyinstaller"
EXE_NAME = "NumberGoUp"
APP_NAME = "Number Go Up"
BUNDLE_ONLY = "--bundle-only"
SMOKE_SECONDS = 180
INNO_FOLDER = "Inno Setup 6"


def project_version() -> str:
    """Return the version in pyproject.toml, such as ``0.3.0``."""
    with (ROOT / "pyproject.toml").open("rb") as stream:
        return str(tomllib.load(stream)["project"]["version"])


def system_name(platform_name: str = sys.platform) -> str:
    """Return ``windows``, ``macos`` or ``linux`` for ``sys.platform``."""
    if platform_name == "win32":
        return "windows"
    if platform_name == "darwin":
        return "macos"
    if platform_name.startswith("linux"):
        return "linux"
    raise SystemExit(f"Can't build for {platform_name}: only Windows, macOS and Linux.")


def arch_name(system: str, machine: str = "", target: str = "") -> str:
    """Return the CPU type for file names: x64 on Windows, else x86_64, arm64 or universal2."""
    if system == "macos" and target:
        return target
    machine = (machine or platform.machine()).lower()
    if machine in {"amd64", "x86_64", "x64"}:
        return "x64" if system == "windows" else "x86_64"
    if machine in {"arm64", "aarch64"}:
        return "arm64"
    return machine


def file_stem(version: str, system: str, arch: str) -> str:
    """Return the shared start of a release file's name: ``NumberGoUp-0.3.0-linux-x86_64``."""
    return f"{EXE_NAME}-{version}-{system}-{arch}"


def executable(system: str) -> Path:
    """Return where the built bundle's program is."""
    if system == "macos":
        return BUNDLES / f"{APP_NAME}.app" / "Contents" / "MacOS" / EXE_NAME
    return BUNDLES / EXE_NAME / (f"{EXE_NAME}.exe" if system == "windows" else EXE_NAME)


def find_iscc(environ: dict[str, str]) -> Path | None:
    """Return Inno Setup's compiler, if it's on PATH or installed in the usual places."""
    found = shutil.which("iscc") or shutil.which("ISCC")
    if found:
        return Path(found)
    for base in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        folder = environ.get(base)
        if not folder:
            continue
        for candidate in (
            Path(folder) / INNO_FOLDER / "ISCC.exe",
            Path(folder) / "Programs" / INNO_FOLDER / "ISCC.exe",
        ):
            if candidate.is_file():
                return candidate
    return None


def find_appimagetool(environ: dict[str, str]) -> Path | None:
    """Return appimagetool, from APPIMAGETOOL or PATH."""
    named = environ.get("APPIMAGETOOL")
    if named:
        return Path(named) if Path(named).is_file() else None
    found = shutil.which("appimagetool") or shutil.which("appimagetool-x86_64.AppImage")
    return Path(found) if found else None


def missing_tool(system: str, environ: dict[str, str]) -> str:
    """Return what to install to make ``system``'s installer ('' if nothing)."""
    if system == "windows" and find_iscc(environ) is None:
        return (
            "Inno Setup isn't installed, so there's no installer. Install it from"
            " https://jrsoftware.org/isdl.php (or: winget install JRSoftware.InnoSetup),"
            f" or run with {BUNDLE_ONLY}."
        )
    if system == "macos" and shutil.which("hdiutil") is None:
        return "hdiutil isn't here (it comes with macOS)."
    if system == "linux" and find_appimagetool(environ) is None:
        return (
            "appimagetool isn't on PATH (or set APPIMAGETOOL to it), so there's no AppImage."
            " Get it from https://github.com/AppImage/appimagetool/releases, or run with"
            f" {BUNDLE_ONLY}."
        )
    return ""


def build_bundle() -> None:
    """Run PyInstaller on the spec, replacing any earlier bundle."""
    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            str(SPEC),
            "--noconfirm",
            "--clean",
            "--distpath",
            str(BUNDLES),
            "--workpath",
            str(WORK),
        ],
        check=True,
        cwd=ROOT,
    )


def smoke_test(program: Path) -> None:
    """Run the bundle's own smoke test; stop the build if it fails."""
    with tempfile.TemporaryDirectory() as folder:
        report = Path(folder) / "smoke.txt"
        environ = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "NUMBERGOUP_SILENT": "1"}
        result = subprocess.run(
            [str(program), "--smoke-test", str(report)],
            env=environ,
            timeout=SMOKE_SECONDS,
            check=False,
        )
        text = report.read_text(encoding="utf-8") if report.exists() else "(no report)"
    print(text.rstrip())
    if result.returncode != 0:
        raise SystemExit(f"The bundle's smoke test failed (exit code {result.returncode}).")


def zip_folder(folder: Path, target: Path) -> None:
    """Zip ``folder`` into ``target``, inside a top folder of the same name."""
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(folder.rglob("*")):
            archive.write(path, Path(folder.name) / path.relative_to(folder))


def tar_folder(folder: Path, target: Path) -> None:
    """Make a .tar.gz of ``folder``, keeping its permissions (the program stays runnable)."""
    with tarfile.open(target, "w:gz") as archive:
        archive.add(folder, arcname=folder.name)


def package_windows(version: str, stem: str, environ: dict[str, str]) -> list[Path]:
    """Make the zip and the Inno Setup installer."""
    portable = DIST / f"{stem}.zip"
    zip_folder(BUNDLES / EXE_NAME, portable)
    iscc = find_iscc(environ)
    assert iscc is not None
    subprocess.run(
        [
            str(iscc),
            "/Q",
            f"/DAppVersion={version}",
            f"/DSourceDir={BUNDLES / EXE_NAME}",
            f"/DOutputDir={DIST}",
            str(PACKAGING / "windows" / "numbergoup.iss"),
        ],
        check=True,
    )
    return [DIST / f"{EXE_NAME}-{version}-setup.exe", portable]


def package_macos(stem: str) -> list[Path]:
    """Make a .dmg with the app and a shortcut to Applications to drag it into."""
    target = DIST / f"{stem}.dmg"
    with tempfile.TemporaryDirectory() as folder:
        staging = Path(folder) / APP_NAME
        staging.mkdir()
        shutil.copytree(BUNDLES / f"{APP_NAME}.app", staging / f"{APP_NAME}.app", symlinks=True)
        (staging / "Applications").symlink_to("/Applications")
        target.unlink(missing_ok=True)
        command = [
            "hdiutil", "create", "-volname", APP_NAME, "-srcfolder", str(staging),
            "-format", "UDZO", "-ov", str(target),
        ]  # fmt: skip
        run_with_retries(command)
    return [target]


def run_with_retries(command: list[str], tries: int = 3, pause: float = 5.0) -> None:
    """Run ``command``, trying again after a pause if it fails (hdiutil is sometimes busy)."""
    for attempt in range(1, tries + 1):
        if subprocess.run(command, check=False).returncode == 0:
            return
        if attempt < tries:
            print(f"{command[0]} failed; trying again ({attempt + 1} of {tries})", flush=True)
            time.sleep(pause)
    raise SystemExit(f"{command[0]} failed {tries} times.")


def make_appdir(appdir: Path) -> None:
    """Lay out an AppDir: the bundle in usr/bin, AppRun, the .desktop file and the icon."""
    shutil.copytree(BUNDLES / EXE_NAME, appdir / "usr" / "bin", symlinks=True)
    shutil.copy2(PACKAGING / "linux" / "AppRun", appdir / "AppRun")
    (appdir / "AppRun").chmod(0o755)
    shutil.copy2(PACKAGING / "linux" / "numbergoup.desktop", appdir / "numbergoup.desktop")
    shutil.copy2(ROOT / "numbergoup" / "data" / "icon.png", appdir / "numbergoup.png")
    shutil.copy2(ROOT / "numbergoup" / "data" / "icon.png", appdir / ".DirIcon")


def package_linux(stem: str, arch: str, environ: dict[str, str]) -> list[Path]:
    """Make the AppImage and a .tar.gz of the bundle."""
    archive = DIST / f"{stem}.tar.gz"
    tar_folder(BUNDLES / EXE_NAME, archive)
    tool = find_appimagetool(environ)
    assert tool is not None
    target = DIST / f"{stem}.AppImage"
    with tempfile.TemporaryDirectory() as folder:
        appdir = Path(folder) / "NumberGoUp.AppDir"
        make_appdir(appdir)
        appimage_arch = {"x86_64": "x86_64", "arm64": "aarch64"}.get(arch, arch)
        subprocess.run(
            [str(tool), str(appdir), str(target)],
            env={**environ, "ARCH": appimage_arch},
            check=True,
        )
    return [target, archive]


def main(arguments: list[str]) -> int:
    bundle_only = BUNDLE_ONLY in arguments
    environ = dict(os.environ)
    system = system_name()
    problem = "" if bundle_only else missing_tool(system, environ)
    if problem:
        print(problem, file=sys.stderr)
        return 2
    version = project_version()
    arch = arch_name(system, target=environ.get("NUMBERGOUP_TARGET_ARCH", ""))
    stem = file_stem(version, system, arch)
    build_bundle()
    smoke_test(executable(system))
    if bundle_only:
        print(f"Bundle (no installer): {executable(system).parent}")
        return 0
    if system == "windows":
        made = package_windows(version, stem, environ)
    elif system == "macos":
        made = package_macos(stem)
    else:
        made = package_linux(stem, arch, environ)
    for path in made:
        print(f"Made {path.relative_to(ROOT)} ({path.stat().st_size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
