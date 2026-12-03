"""Stand-ins the Qt tests share. Not a test module itself (no ``test_`` prefix)."""

from __future__ import annotations

from typing import Any
from unittest import mock

from PySide6.QtWidgets import QMenu


def choosing(module: object, label: str) -> Any:
    """Patch ``module``'s ``QMenu`` so showing a menu picks the entry starting with ``label``.

    Patching ``QMenu.exec`` itself doesn't work: PySide calls it on the C++ side.
    """

    class Picking(QMenu):
        def exec(self, *_args: object) -> None:
            next(a for a in self.actions() if a.text().startswith(label)).trigger()

    return mock.patch.object(module, "QMenu", Picking)
