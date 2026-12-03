"""Number Go Up on Android (Flet): the companion app.

``tools/build_android.py`` copies the ``numbergoup`` package in beside this file
before building. Run from the repository (``flet run mobile/src/main.py``), it uses
the repository's copy instead, so desktop testing always sees the latest code.
"""

import sys
from pathlib import Path

_REPOSITORY = Path(__file__).resolve().parent.parent.parent
if (_REPOSITORY / "numbergoup" / "__init__.py").is_file():
    sys.path.insert(0, str(_REPOSITORY))

import flet as ft  # noqa: E402 - after the path is set

from numbergoup.ui_mobile.views.app import main  # noqa: E402

ft.run(main)
