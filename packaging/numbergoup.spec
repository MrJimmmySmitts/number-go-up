# PyInstaller spec for the desktop app: one folder, windowed, with the app's data files.
#
# Build with tools/build_desktop.py (it runs this, then makes the installer):
#
#     python tools/build_desktop.py

from pathlib import Path

ROOT = Path(SPECPATH).parent  # noqa: F821 - PyInstaller defines SPECPATH
ICONS = ROOT / "packaging" / "icons"
EXE_NAME = "NumberGoUp"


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
    pathex=[str(ROOT), *(str(ROOT / "libs" / n / "src") for n in ("arcadekit", "sketchkit", "sealbox"))],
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

icon = ICONS / "numbergoup.ico"  # Windows shows it; Linux uses the .desktop file's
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
