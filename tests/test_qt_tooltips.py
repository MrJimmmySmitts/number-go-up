"""Tests for tooltips (Qt): each one says something, and the Tooltips setting.

On the Town Square, its pages and its windows, no tooltip only repeats the words
of the element it's on (a "Save" button's "Save the goal", or its name and a line
of flavour), and every button that shows only a symbol is named by one. An
element with nothing to say has no tooltip at all: there's no catch-all.
"""

from __future__ import annotations

import html
import os
import re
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
        QApplication,
        QLabel,
        QLineEdit,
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
from numbergoup.wording.tips import TIPS_SETTING, TipLevel, tip_level_named

CHEAP = ScryptCost(n=2**10)
THURSDAY = date(2026, 12, 10)
CART = "# Launch the cart\n## Advice {cart}\n- [ ] Checkpoint: Book a mentor\n  https://x.org\n"


def plain(text: str) -> str:
    """Return ``text`` (a label's or a tooltip's) as bare words, in lower case."""
    text = re.sub(r"<span style=\"color: [^\"]*; font-style: italic;\">.*?</span>", " ", text)
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    return " ".join(re.findall(r"[^\W_]+", text.casefold()))


def owner(widget: QWidget) -> str:
    """Return the name of the app's class ``widget`` belongs to, for a failure's message."""
    above = widget.parentWidget()
    while above is not None and not type(above).__module__.startswith("numbergoup"):
        above = above.parentWidget()
    return type(above).__name__


def pointless(root: QWidget) -> list[str]:
    """Return the elements under ``root`` whose tooltip says no more than they do.

    That is a tooltip with nothing in it but the element's own words (with or without
    flavour), and a button showing only a symbol with no tooltip to name it.
    """
    found = []
    for widget in root.findChildren(QWidget):
        if not isinstance(widget, (QAbstractButton, QLabel, QLineEdit)):
            continue
        if not widget.isVisibleTo(root):
            continue
        own = plain(widget.text())
        tip = plain(widget.toolTip())
        if widget.toolTip() and tip in ("", own):
            found.append(f"{owner(widget)}: {widget.text()!r} says nothing")
        symbol = isinstance(widget, QAbstractButton) and widget.text().strip() and not own
        if symbol and not widget.toolTip() and not widget.accessibleName():
            found.append(f"{owner(widget)}: {widget.text()!r} isn't named")
    return found


class LevelTests(unittest.TestCase):
    def test_plain_drops_markup_flavour_and_symbols(self) -> None:
        tip = (
            '<p><span>＋ Save</span><br><span style="color: #fff; font-style: italic;">'
            "&ldquo;Shiny.&rdquo;</span></p>"
        )
        self.assertEqual(plain(tip), "save")
        self.assertEqual(plain("‹"), "")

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
        missing = [line for root in roots for line in pointless(root)]
        self.assertEqual(missing, [], "\n".join(missing))

    def test_the_town_square_and_its_pages(self) -> None:
        missing: list[str] = []
        tasks = present(self.window.panels).board.tasks
        for key in ("daily", "duties"):
            tasks.show_list(key)
            self.app.processEvents()
            missing += pointless(self.window)
        state = import_quest(self.book.quest_board, CART)
        self.window.open_quest(state.quest.id)
        self.app.processEvents()
        missing += pointless(self.window)
        self.window.close_quest()
        self.window.open_calendar(THURSDAY)
        self.app.processEvents()
        missing += pointless(self.window)
        unique = sorted(set(missing))
        self.assertEqual(unique, [], "\n".join(unique))

    def test_the_windows(self) -> None:
        from numbergoup.ui_qt.budget.goal_dialog import GoalDialog
        from numbergoup.ui_qt.budget.money_dialog import MoneyDialog
        from numbergoup.ui_qt.calendar.event_dialog import EventDialog
        from numbergoup.ui_qt.licence.dialog import LicenceDialog
        from numbergoup.ui_qt.quest_board.craft import CraftDialog
        from numbergoup.ui_qt.quest_board.dialogs import StageDialog, StepDialog
        from numbergoup.ui_qt.quest_board.tome import TomeDialog
        from numbergoup.ui_qt.windows.new_task_dialog import NewTaskDialog
        from numbergoup.ui_qt.windows.records import RecordsWindow
        from numbergoup.ui_qt.windows.theme_dialog import ThemeDialog

        state = import_quest(self.book.quest_board, CART)
        window = self.window
        made: list[QWidget] = [
            GoalDialog(window), MoneyDialog(window, Flow.SPENDING), EventDialog(window, THURSDAY),
            LicenceDialog(window), CraftDialog(window), CraftDialog(window, state),
            StepDialog(window, state), StepDialog(window, state, state.steps[0]),
            StageDialog(window, state, state.stages[0]), TomeDialog(window), NewTaskDialog(window),
            RecordsWindow(window), ThemeDialog(window),
        ]  # fmt: skip
        missing: list[str] = []
        for dialog in made:
            dialog.show()
            self.app.processEvents()
            missing += pointless(dialog)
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
            missing += pointless(mini)
        unique = sorted(set(missing))
        self.assertEqual(unique, [], "\n".join(unique))

    def test_the_level_decides_what_shows(self) -> None:
        filter_ = ThemedTips(self.app)
        label = QLabel("Gold", self.window)
        label.show()
        event = QHelpEvent(QEvent.Type.ToolTip, QPoint(1, 1), label.mapToGlobal(QPoint(1, 1)))
        self.assertFalse(filter_.eventFilter(label, event), "nothing to say: no tooltip")
        tips.set_level(TipLevel.USEFUL)
        QToolTip.hideText()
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
