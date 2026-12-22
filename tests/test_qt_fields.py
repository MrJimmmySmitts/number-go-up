"""Fields, drop-downs and dialogs wear the theme, whatever the computer's light or dark mode."""

from __future__ import annotations

import os
import unittest
from collections import Counter
from typing import Any

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up

try:
    from PySide6.QtGui import QColor, QPalette
    from PySide6.QtWidgets import (
        QApplication,
        QComboBox,
        QDialog,
        QMessageBox,
        QPlainTextEdit,
        QWidget,
    )
    from qt_fakes import qt_app
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from numbergoup.palette import THEMES, Background, Highlight


def behind(widget: Any) -> str:
    """Return the colour most of ``widget`` is drawn in: what its words are on."""
    image = widget.grab().toImage()
    across, down = range(image.width()), range(image.height())
    found = Counter(image.pixelColor(x, y).name().upper() for x in across for y in down)
    return found.most_common(1)[0][0]


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class FieldTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = qt_app()
        self.addCleanup(QApplication.setPalette, QPalette(QApplication.palette()))

    def test_they_wear_the_theme_on_a_light_computer_and_a_dark_one(self) -> None:
        from arcadeshell.qt.drop_down import DropDown

        from numbergoup.ui_qt.style import stylesheet

        for background in Background:
            colours = THEMES[(background, Highlight.GOLD)]
            for system in ("#F0F0F0", "#202020"):
                with self.subTest(background=background.value, system=system):
                    QApplication.setPalette(QPalette(QColor(system)))
                    window = QWidget()
                    self.addCleanup(window.close)
                    window.setStyleSheet(stylesheet(colours))
                    picker, plain = DropDown(window), QComboBox(window)
                    typed = DropDown(window)
                    typed.setEditable(True)
                    key = QPlainTextEdit(window)
                    for widget in (picker, plain, typed, key):
                        widget.resize(240, 44)
                    for listed in (picker, plain):
                        listed.addItems(["Food", "Rent", "Travel"])
                    window.show()
                    for widget in (picker, plain, typed, key):
                        self.assertEqual(behind(widget), colours.field.upper())
                    for dialog in (QDialog(window), QMessageBox(window)):
                        dialog.resize(240, 90)
                        self.assertEqual(behind(dialog), colours.surface.upper())
                    picker.showPopup()
                    self.assertEqual(behind(picker.view()), colours.surface.upper())
                    picker.hidePopup()
                    self.assertTrue(picker.property("ownArrow"), "styled, it needs its own")

    def test_every_drop_down_in_the_app_draws_its_arrow(self) -> None:
        """A plain combo box, styled, would show the system's arrow in a box of its own."""
        from pathlib import Path

        import numbergoup.ui_qt

        root = Path(numbergoup.ui_qt.__file__).parent
        plain = [p.name for p in root.rglob("*.py") if "QComboBox()" in p.read_text("utf-8")]
        self.assertEqual(plain, [])


if __name__ == "__main__":
    unittest.main()
