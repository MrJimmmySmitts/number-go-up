# PyInstaller spec for the desktop app: one folder, windowed, with the app's data files.
#
# Build with tools/build_desktop.py (it runs this, then makes the installer):
#
#     python tools/build_desktop.py
#
# On macOS, NUMBERGOUP_TARGET_ARCH picks the CPU type (x86_64, arm64 or universal2;
# universal2 needs a universal2 Python). It also wraps the folder as "Number Go Up.app".

import os
import re
import sys
from pathlib import Path

ROOT = Path(SPECPATH).parent  # noqa: F821 - PyInstaller defines SPECPATH
ICONS = ROOT / "packaging" / "icons"
NAME = "Number Go Up"
EXE_NAME = "NumberGoUp"


def version() -> str:
    text = (ROOT / "numbergoup" / "domain" / "about.py").read_text(encoding="utf-8")
    return re.search(r'^VERSION = "([^"]+)"', text, re.MULTILINE).group(1)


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
    pathex=[str(ROOT)],
    datas=[(str(ROOT / "numbergoup" / "data"), "numbergoup/data")],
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
exe = EXE(  # noqa: F821
    pyz,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name=EXE_NAME,
    console=False,
    icon=str(icon),
    target_arch=os.environ.get("NUMBERGOUP_TARGET_ARCH") or None,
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
    app = BUNDLE(  # noqa: F821
        collected,
        name=f"{NAME}.app",
        icon=str(icon),
        bundle_identifier="com.alloworld.numbergoup",
        version=version(),
        info_plist={
            "CFBundleDisplayName": NAME,
            "CFBundleShortVersionString": version(),
            "NSHighResolutionCapable": True,
            "NSHumanReadableCopyright": "Copyright (c) 2026 AlloWorld Inc. MIT License.",
            "NSLocalNetworkUsageDescription": (
                "Number Go Up syncs with your phone over your own Wi-Fi."
            ),
            "LSApplicationCategoryType": "public.app-category.productivity",
        },
    )
