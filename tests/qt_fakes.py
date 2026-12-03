"""Stand-ins the Qt tests share. Not a test module itself (no ``test_`` prefix)."""

from __future__ import annotations

from contextlib import AbstractContextManager
from unittest import mock

from PySide6.QtWidgets import QApplication, QMenu


def qt_app() -> QApplication:
    """The one QApplication every Qt test shares, made on first use."""
    existing = QApplication.instance()
    if isinstance(existing, QApplication):
        return existing
    return QApplication([])


def choosing(module: object, label: str) -> AbstractContextManager[object]:
    """Patch ``module``'s ``QMenu`` so showing a menu picks the entry starting with ``label``.

    Patching ``QMenu.exec`` itself doesn't work: PySide calls it on the C++ side.
    """

    class Picking(QMenu):
        def exec(self, *_args: object) -> None:  # type: ignore[override] # only ever shown
            next(a for a in self.actions() if a.text().startswith(label)).trigger()

    return mock.patch.object(module, "QMenu", Picking)
