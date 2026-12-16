"""What About says, on the desktop and the phone: the version, the maker and the licence.

``VERSION`` must match ``pyproject.toml`` and ``mobile/pyproject.toml`` (a test checks):
a bundled app can't read those files, so the version it shows lives here.
"""

from __future__ import annotations

from numbergoup.domain.constants import APP_NAME

VERSION = "0.10.1"
MAKER = "AlloWorld"
ABN = "74 158 953 936"
"""The maker's Australian Business Number: it sells the app under that name."""
YEAR = 2026
PRIVACY_URL = "https://alloworld.com.au/privacy/number-go-up/"  # built from docs/privacy.md
SOURCE_URL = "https://github.com/MrJimmmySmitts/number-go-up"


def title_text() -> str:
    """Return the name and version, such as ``Number Go Up 0.2.0``."""
    return f"{APP_NAME} {VERSION}"


MUSIC_CREDIT = "“Town Theme” by cynicmusic.com, pixelsphere.org"
"""Who made the town theme, as its maker asks to be credited."""


def about_lines() -> list[str]:
    """Return what About says under the title, one paragraph a line."""
    return [
        "Level up by doing real-life tasks.",
        f"© {YEAR} {MAKER} (ABN {ABN}), Victoria, Australia. All rights reserved.",
        "Collects nothing: no accounts, no servers, no tracking. Your profiles stay on your"
        " own devices, encrypted, and sync only over your Wi-Fi.",
        f"Privacy policy: {PRIVACY_URL}",
        f"Source code: {SOURCE_URL}",
        f"Music: {MUSIC_CREDIT}",
    ]
