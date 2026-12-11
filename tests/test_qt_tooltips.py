"""Tests for tooltips (Qt): every control says something, and the Tooltips setting.

Every button, field, picker and slider on the Town Square, its pages and its
windows has a tooltip of its own, or sits in an element that has one (a task
card, say). Anything else (a label, a bar) gets a card of flavour at Full.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

from checks import add_default_tasks, import_quest, present, unlock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtCore import QEvent, QPoint
    from PySide6.QtGui import QHelpEvent
    from PySide6.QtWidgets import (
        QAbstractButton,
        QAbstractSlider,
        QAbstractSpinBox,
        QApplication,
        QComboBox,
        QLabel,
        QLineEdit,
        QPlainTextEdit,
        QScrollBar,
        QTextEdit,
        QToolTip,
        QWidget,
    )
    from qt_fakes import qt_app

    from numbergoup.ui_qt import tips
    from numbergoup.ui_qt.widgets.tip import ThemedTips
except ImportError:  # the desktop UI is optional on a phone build
    QApplication = None  # type: ignore[assignment,misc]

from sealbox.keys import ScryptCost

from numbergoup.domain.budget import Flow
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.wording.tips import FLAVOUR, TIPS_SETTING, TipLevel, flavour, tip_level_named

CHEAP = ScryptCost(n=2**10)
THURSDAY = date(2026, 12, 10)
CART = "# Launch the cart\n## Advice {cart}\n- [ ] Checkpoint: Book a mentor\n  https://x.org\n"


def untipped(root: QWidget) -> list[str]:
    """Return the controls under ``root`` that show with no tooltip of theirs or above."""
    kinds = (
        QAbstractButton, QAbstractSlider, QAbstractSpinBox, QComboBox, QLineEdit,
        QPlainTextEdit, QTextEdit,
    )  # fmt: skip
    found = []
    for widget in root.findChildren(QWidget):
        if not isinstance(widget, kinds) or not widget.isVisibleTo(root):
            continue
        if isinstance(widget, QScrollBar):
            continue  # Qt's own scroll bars: nothing to say about them
        above: QWidget | None = widget
        while above is not None and not above.toolTip():
            above = above.parentWidget()
        if above is None:
            owner = widget.parentWidget()
            while owner is not None and not type(owner).__module__.startswith("numbergoup"):
                owner = owner.parentWidget()
            text = getattr(widget, "text", lambda: "")()
            found.append(f"{type(owner).__name__}: {type(widget).__name__} {text!r}")
    return found


class FlavourTests(unittest.TestCase):
    def test_the_same_element_always_gets_the_same_line(self) -> None:
        self.assertEqual(flavour("QPushButton:Save"), flavour("QPushButton:Save"))
        self.assertIn(flavour("anything"), FLAVOUR)
        lines = {flavour(f"key {n}") for n in range(200)}
        self.assertGreater(len(lines), len(FLAVOUR) // 2, "spread across the bank")

    def test_a_stored_level_that_isnt_one_is_full(self) -> None:
        self.assertIs(tip_level_named("useful"), TipLevel.USEFUL)
        for hostile in ("", None, 3, "OFF", "'; DROP TABLE settings; --"):
            self.assertIs(tip_level_named(hostile), TipLevel.FULL)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class TooltipTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def setUp(self) -> None:
        from numbergoup.ui_qt.app import MainWindow

        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        store = ProfileStore(Path(self._dir.name), cost=CHEAP)
        database, _ = store.create("Jim", "correct horse")
        self.book = Book(database, clock=lambda: THURSDAY)
        add_default_tasks(self.book)
        self.addCleanup(unlock(self.book))
        self.window = MainWindow(self.book)
        if self.window.survey_open:
            self.window.close_survey()
        self.window.resize(1900, 1000)
        self.window.show()
        self.app.processEvents()
        self.addCleanup(self.window.close)
        self.addCleanup(tips.set_level, TipLevel.FULL)

    def check(self, *roots: QWidget) -> None:
        self.app.processEvents()
        missing = [line for root in roots for line in untipped(root)]
        self.assertEqual(missing, [], "\n".join(missing))

    def test_the_town_square_and_its_pages(self) -> None:
        missing: list[str] = []
        for board in present(self.window.panels).boards:
            for view in ("daily", "duties", "challenges"):
                board.show_view(view)
                self.app.processEvents()
                missing += untipped(self.window)
        state = import_quest(self.book.quest_board, CART)
        self.window.open_quest(state.quest.id)
        self.app.processEvents()
        missing += untipped(self.window)
        self.window.close_quest()
        self.window.open_calendar(THURSDAY)
        self.app.processEvents()
        missing += untipped(self.window)
        unique = sorted(set(missing))
        self.assertEqual(unique, [], "\n".join(unique))

    def test_the_windows(self) -> None:
        from numbergoup.ui_qt.budget.goal_dialog import GoalDialog
        from numbergoup.ui_qt.budget.money_dialog import MoneyDialog
        from numbergoup.ui_qt.calendar.event_dialog import EventDialog
        from numbergoup.ui_qt.licence.dialog import LicenceDialog
        from numbergoup.ui_qt.quest_board.dialogs import QuestDialog, StageDialog, StepDialog
        from numbergoup.ui_qt.quest_board.forge import ForgeDialog
        from numbergoup.ui_qt.quest_board.tome import TomeDialog
        from numbergoup.ui_qt.windows.new_task_dialog import NewTaskDialog
        from numbergoup.ui_qt.windows.records import RecordsWindow
        from numbergoup.ui_qt.windows.theme_dialog import ThemeDialog

        state = import_quest(self.book.quest_board, CART)
        window = self.window
        made: list[QWidget] = [
            GoalDialog(window), MoneyDialog(window, Flow.SPENDING), EventDialog(window, THURSDAY),
            LicenceDialog(window), QuestDialog(window), StepDialog(window, state),
            StepDialog(window, state, state.steps[0]), StageDialog(window, state, state.stages[0]),
            ForgeDialog(window), TomeDialog(window), NewTaskDialog(window), RecordsWindow(window),
            ThemeDialog(window),
        ]  # fmt: skip
        missing: list[str] = []
        for dialog in made:
            dialog.show()
            self.app.processEvents()
            missing += untipped(dialog)
            dialog.close()
        unique = sorted(set(missing))
        self.assertEqual(unique, [], "\n".join(unique))

    def test_the_mini_view(self) -> None:
        self.window.open_mini()
        from numbergoup.ui_qt.windows.mini_tabs import KEYS

        mini = present(self.window.mini)
        missing: list[str] = []
        for key in KEYS:
            mini.show_page(key)
            self.app.processEvents()
            missing += untipped(mini)
        unique = sorted(set(missing))
        self.assertEqual(unique, [], "\n".join(unique))

    def test_the_level_decides_what_shows(self) -> None:
        filter_ = ThemedTips(self.app)
        label = QLabel("Gold", self.window)
        label.show()
        event = QHelpEvent(QEvent.Type.ToolTip, QPoint(1, 1), label.mapToGlobal(QPoint(1, 1)))
        self.assertTrue(filter_.eventFilter(label, event), "a fallback card at Full")
        self.assertIn(flavour("QLabel:Gold"), QToolTip.text().replace("&#x27;", "'"))
        tips.set_level(TipLevel.USEFUL)
        QToolTip.hideText()
        self.assertFalse(filter_.eventFilter(label, event), "nothing where flavour was all")
        label.setToolTip(
            '<p><span>Gold</span><br><span style="color: #fff; font-style: italic;">'
            "&ldquo;Shiny.&rdquo;</span></p>"
        )
        self.assertTrue(filter_.eventFilter(label, event))
        self.assertNotIn("Shiny", QToolTip.text())
        tips.set_level(TipLevel.OFF)
        QToolTip.hideText()
        self.app.processEvents()
        shown = QToolTip.text()
        self.assertTrue(filter_.eventFilter(label, event), "eaten")
        self.assertEqual(QToolTip.text(), shown, "nothing new shown")

    def test_the_setting_is_kept_and_read_at_start(self) -> None:
        menu = present(self.window.title_bar).settings.tips
        menu.choose(TipLevel.USEFUL)
        self.assertEqual(self.book.setting(TIPS_SETTING, ""), "useful")
        self.assertIs(tips.level(), TipLevel.USEFUL)
        tips.set_level(TipLevel.FULL)
        self.assertIs(tips.stored_level(self.book), TipLevel.USEFUL)


if __name__ == "__main__":
    unittest.main()
