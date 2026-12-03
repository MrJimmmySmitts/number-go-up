"""Where the phone app keeps its profiles."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

PHONE_STORAGE_VARIABLE = "FLET_APP_STORAGE_DATA"  # set by Flet in a built app
OVERRIDE_VARIABLE = "NUMBERGOUP_PHONE_DATA"  # for trying the phone app on a computer
DATA_FOLDER_NAME = "NumberGoUp"


def phone_data_dir() -> Path:
    """Return the folder for the phone app's profiles.

    On the phone that's the app's private storage. On a computer (``flet run``)
    it's ``NUMBERGOUP_PHONE_DATA`` if set, else a temporary folder, so trying
    the phone app never touches the desktop app's profiles.
    """
    override = os.environ.get(OVERRIDE_VARIABLE)
    if override:
        return Path(override)
    phone = os.environ.get(PHONE_STORAGE_VARIABLE)
    if phone:
        return Path(phone) / DATA_FOLDER_NAME
    return Path(tempfile.gettempdir()) / "numbergoup-phone"
