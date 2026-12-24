# PyInstaller spec for the desktop app: one folder, windowed, with the app's data files;
# on macOS, that folder made into an app (Number Go Up.app).
#
# Build with tools/build_desktop.py (it runs this, then makes the installer):
#
#     python tools/build_desktop.py

import sys
import tomllib
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files

ROOT = Path(SPECPATH).parent  # noqa: F821 - PyInstaller defines SPECPATH
ICONS = ROOT / "packaging" / "icons"
EXE_NAME = "NumberGoUp"
APP_NAME = "Number Go Up"
BUNDLE_ID = "com.alloworld.numbergoup"  # the phone app's too (mobile/pyproject.toml's org)
with (ROOT / "pyproject.toml").open("rb") as stream:
    VERSION = tomllib.load(stream)["project"]["version"]


# The phone's UI and the build tools never run on the desktop.
EXCLUDES = [
    "numbergoup.ui_mobile",
    "flet",
    "flet_audio",
    "flet_desktop",
    "PIL",
    "tkinter",
    "unittest",
    "pydoc",
]

analysis = Analysis(  # noqa: F821
    [str(ROOT / "NumberGoUp.pyw")],
    pathex=[str(ROOT)],  # the libraries (alloworld-kits) are installed packages
    datas=[
        (str(ROOT / "numbergoup" / "data"), "numbergoup/data"),
        *collect_data_files("fortuneteller"),  # the deals that can be won
    ],
    hiddenimports=["numbergoup.smoke"],
    excludes=EXCLUDES,
    noarchive=False,
)


def needed(entry) -> bool:
    """Leave out Qt's software OpenGL (widgets don't use OpenGL) and its translations."""
    destination = entry[0].replace("\\", "/")
    return "opengl32sw" not in destination and "/translations/" not in destination


analysis.binaries = [entry for entry in analysis.binaries if needed(entry)]
analysis.datas = [entry for entry in analysis.datas if needed(entry)]
pyz = PYZ(analysis.pure)  # noqa: F821

icon = ICONS / ("numbergoup.icns" if sys.platform == "darwin" else "numbergoup.ico")
# Windows shows the .ico; Linux uses the .desktop file's; the .app the .icns.
exe = EXE(  # noqa: F821
    pyz,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name=EXE_NAME,
    console=False,
    icon=str(icon),
    upx=False,  # UPX-packed files upset antivirus programs
)
collected = COLLECT(  # noqa: F821
    exe,
    analysis.binaries,
    analysis.datas,
    name=EXE_NAME,
    upx=False,
)

if sys.platform == "darwin":
    BUNDLE(  # noqa: F821
        collected,
        name=f"{APP_NAME}.app",
        icon=str(ICONS / "numbergoup.icns"),
        bundle_identifier=BUNDLE_ID,
        version=VERSION,
        info_plist={
            "CFBundleName": APP_NAME,
            "CFBundleDisplayName": APP_NAME,
            "CFBundleShortVersionString": VERSION,
            "CFBundleVersion": VERSION,
            "LSApplicationCategoryType": "public.app-category.productivity",
            "LSMinimumSystemVersion": "12.0",  # Qt 6.8's oldest macOS
            "NSHighResolutionCapable": True,
            "NSRequiresAquaSystemAppearance": False,  # dark mode's title bar too
            # macOS 15 and later ask before an app talks on the local network: the phone sync.
            "NSLocalNetworkUsageDescription": (
                f"{APP_NAME} finds your phone on your Wi-Fi to sync your profile with it."
                " Nothing leaves your network."
            ),
            "NSHumanReadableCopyright": "Copyright (C) 2026 AlloWorld",
        },
    )
