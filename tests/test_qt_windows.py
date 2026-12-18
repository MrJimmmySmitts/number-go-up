"""Tests for the Qt Records window, new-task dialog and mini window, run offscreen."""

from __future__ import annotations

import os
import sys
import tempfile
import time
import unittest
from contextlib import AbstractContextManager
from pathlib import Path
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QWidget
    from qt_fakes import choosing, qt_app
    from shiboken6 import isValid
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from checks import add_default_tasks, import_quest, present, unlock
from sealbox.keys import ScryptCost

from numbergoup.domain.notes import NoteColour
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.domain.window_place import Dock, Place
from numbergoup.games.cabinets import Cabinet
from numbergoup.palette import Background, Highlight
from numbergoup.pocket.today import today_of
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book

try:
    from numbergoup.ui_qt import hold as hold_module
except ImportError:  # no PySide6
    hold_module = None  # type: ignore[assignment]

CHEAP = ScryptCost(n=2**10)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class QtWindowTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def setUp(self) -> None:
        from numbergoup.ui_qt.app import MainWindow

        self._dir = tempfile.TemporaryDirectory()
        self.store = ProfileStore(Path(self._dir.name), cost=CHEAP)
        database, _ = self.store.create("Jim", "correct horse")
        self.profile_id = self.store.profiles()[0].id
        self.book = Book(database)
        add_default_tasks(self.book)
        self.window = MainWindow(self.book)
        self.window.show()
        self.settle()

    def tearDown(self) -> None:
        self.window.close()
        self._dir.cleanup()

    def settle(self, seconds: float = 0.05) -> None:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.app.processEvents()
            time.sleep(0.005)

    def status(self) -> str:
        return present(self.window._status).text()

    def log(self, title: str) -> int:
        task_id = self.book.tasks.find(title)[0].task.id
        self.book.tasks.log(task_id)
        self.settle()
        return task_id

    # ----- Records -----

    def test_records_lists_today_and_undo_works(self) -> None:
        self.window.open_records()
        records = present(self.window.records)
        self.assertIsNotNone(records)
        self.assertEqual(records.undo_buttons(), [])
        task_id = self.log("Make the bed")
        buttons = records.undo_buttons()
        self.assertEqual(len(buttons), 1, "Records updates when a task is done")
        buttons[0].click()
        self.settle()
        self.assertFalse(self.book.tasks.find("Make the bed")[0].done_today)
        self.assertEqual(records.undo_buttons(), [])
        self.assertIn("Undone", self.status())
        del task_id

    def test_records_gathers_streaks_quests_and_the_games(self) -> None:
        self.window.open_records()
        records = present(self.window.records)

        def shown() -> list[str]:
            self.settle()  # the old page goes once it's replaced
            return [label.text() for label in records.findChildren(QLabel)]

        for heading in ("STREAKS", "WEEKLY STREAKS", "QUEST BOARD", "SIDE QUESTS"):
            self.assertIn(heading, shown())
        self.assertIn("JOURNAL STREAK", shown())
        self.assertIn("Play a Side Quest: its best games show up here.", shown())
        state = import_quest(self.book.quest_board, "# Bake bread\n\n- [ ] Knead\n")
        self.book.quest_board.tick(state.steps[0].id)
        self.book.arcade.finish(Cabinet.SNAKE, 340, "classic", 12.0)
        records.refresh()
        texts = shown()
        self.assertIn("QUESTS FINISHED", texts)
        self.assertIn("Bake bread", texts)
        self.assertIn("🧭 Expeditions", texts)
        self.assertIn("340", texts)
        self.assertIn("Classic", texts)

        records.tabs.buttons["numbers"].click()  # Numbers: everything counted
        self.log("Make the bed")
        texts = shown()
        for heading in ("WORDS", "WHEN YOU GET THINGS DONE", "ALL TIME", "YOU ARE A"):
            self.assertIn(heading, texts)
        self.assertNotIn("QUEST BOARD", texts, "Bests' sections stay on Bests")
        self.assertIn("game", texts, "one game: the unit is singular")
        records.show_tab("bests")
        self.assertIn("QUEST BOARD", shown())

    def test_records_charts_tab_draws_each_chart_and_switches_period(self) -> None:
        from PySide6.QtCore import QPointF

        self.window.open_records()
        records = present(self.window.records)
        records.tabs.buttons["charts"].click()
        self.settle()
        views = records.chart_views
        self.assertEqual([v.chart.key for v in views], ["tasks", "xp", "stats", "rarity", "words"])
        self.assertTrue(all(v.chart.empty for v in views))
        for view in views:
            self.assertFalse(view.grab().isNull(), "an empty chart still draws")
        self.log("Drink water")
        records.refresh()
        self.settle()
        tasks = records.chart_views[0]
        self.assertEqual(len(tasks.chart.buckets), 30)
        self.assertEqual(tasks.chart.series[0].values[-1], 1)
        right = QPointF(tasks.width() - 6, 80)
        self.assertEqual(tasks.bucket_at(right), 29, "the last bar is today")
        self.assertIsNone(tasks.bucket_at(QPointF(2, 80)), "over the axis numbers: no bar")
        self.assertFalse(tasks.grab().isNull())
        stats = records.chart_views[2]
        self.assertGreater(stats.sizeHint().height(), tasks.sizeHint().height(), "a legend")
        switch = records.findChildren(QPushButton)
        months = next(b for b in switch if b.text() == "12 months")
        months.click()
        self.settle()
        self.assertEqual(len(records.chart_views[0].chart.buckets), 12)
        self.assertEqual(records.tab, "charts", "the period changes, the tab stays")

    def test_records_follows_the_theme_and_forgets_itself_when_closed(self) -> None:
        self.window.open_records()
        self.window.set_theme(Background.ABYSS, Highlight.ARCANE)
        self.assertIsNotNone(self.window.records)
        present(self.window.records).close()
        self.settle()
        self.assertIsNone(self.window.records)

    # ----- new task -----

    def test_adding_a_task_with_the_dialog(self) -> None:
        dialog = self.window.new_task("Juggle three balls")
        dialog.set_rarity(Rarity.RARE)
        dialog.toggle_day(1)  # Monday
        self.assertIn("Weekly duty", dialog.schedule_note())
        dialog.add()
        self.settle()
        task = self.book.tasks.find("Juggle three balls")[0].task
        self.assertEqual((task.rarity, task.weekdays), (Rarity.RARE, 1))
        self.assertEqual(task.skills, (Skill.DEXTERITY,), "its legacy stat, guessed unseen")
        self.assertFalse(isValid(dialog), "the dialog closes (and deletes itself)")
        self.assertIn("Added", self.status())

    def test_dialog_stays_open_when_the_task_is_invalid(self) -> None:
        dialog = self.window.new_task("")
        dialog.add()
        self.assertTrue(dialog.isVisible())
        self.assertTrue(self.status(), "the problem is reported")
        dialog.toggle_every_day()
        self.assertIn("Every day", dialog.schedule_note())
        dialog.reject()

    def test_the_dialog_menus_and_days_after_every_day(self) -> None:
        from numbergoup.domain.categories import Category
        from numbergoup.ui_qt.windows import new_task_dialog

        def choose(label: str) -> AbstractContextManager[object]:
            return choosing(new_task_dialog, label)

        dialog = self.window.new_task("Juggle three balls")
        self.addCleanup(dialog.reject)
        with choose(Category.HOBBIES.label):
            dialog._choose_category()
        self.assertIs(dialog.category(), Category.HOBBIES)
        with choose(Rarity.EPIC.label):
            dialog._choose_rarity()
        self.assertIs(dialog.rarity, Rarity.EPIC)
        dialog.toggle_every_day()
        dialog.toggle_day(1 << 4)  # from every day, picking a day means just that day
        self.assertEqual(dialog.weekdays, 1 << 4)
        self.assertIn("Fri", dialog.schedule_note())

    def test_board_new_button_opens_the_dialog_with_the_search_text(self) -> None:
        tools = present(self.window.panels).board.tools
        QTest.keyClicks(tools.search, "kayak")
        with mock.patch.object(self.window, "new_task") as opened:
            tools.new.click()
        opened.assert_called_once_with("kayak", None)

    # ----- mini window -----

    def test_mini_window_lists_holds_and_adds(self) -> None:
        self.log("Make the bed")
        self.window.open_mini()
        mini = present(self.window.mini)
        self.assertIsNotNone(mini)
        self.assertFalse(self.window.isVisible(), "the full window steps aside")
        titles = [row.task.title for row in mini.rows()]
        self.assertNotIn("Make the bed", titles, "done tasks aren't listed")
        row = mini.rows()[0]
        QTest.mousePress(row, Qt.MouseButton.LeftButton, pos=QPoint(10, 10))
        later = time.monotonic() + 30
        frozen = mock.Mock(monotonic=mock.Mock(return_value=later))

        def done() -> bool:
            return bool(self.book.tasks.find(row.task.title)[0].done_today)

        with mock.patch.object(hold_module, "time", frozen):
            end = time.monotonic() + 5  # (until the hold's timer ticks: a busy runner is slow)
            while not done() and time.monotonic() < end:
                self.settle()
        self.settle()
        self.assertTrue(done())
        QTest.keyClicks(mini.tasks.quick_add, "Feed the fish")
        mini.tasks.add()
        self.assertTrue(self.book.tasks.find("Feed the fish"))
        self.assertEqual(mini.tasks.quick_add.text(), "")

    def test_a_maximised_window_comes_back_from_mini_view_full_size(self) -> None:
        self.window.showNormal()
        self.settle()
        self.window.resize(900, 700)  # its normal size, smaller than the screen
        self.window.showMaximized()
        self.settle()
        full = self.window.size()
        for _ in range(2):  # (twice: the second return went wrong as the first)
            self.window.open_mini()
            self.settle()
            self.window.close_mini()
            self.settle()
            self.assertTrue(self.window.isMaximized())
            self.assertEqual(self.window.size(), full, "maximised, and laid out to fill it")

    def test_mini_controls_are_remembered_and_full_view_returns(self) -> None:
        self.window.open_mini()
        mini = present(self.window.mini)
        self.assertTrue(mini.windowFlags() & Qt.WindowType.FramelessWindowHint, "its own frame")
        mini.toggle_on_top()
        self.assertFalse(self.book.setting("mini.on_top", None))
        mini.toggle_on_top()
        self.assertTrue(mini.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
        with mock.patch("numbergoup.ui_qt.display.QGuiApplication") as gui:
            gui.platformName.return_value = "wayland"  # it can't keep a window on top
            mini.toggle_on_top()
            mini.toggle_on_top()
        self.assertTrue(self.book.setting("mini.on_top", None), "the choice is kept")
        self.assertFalse(mini.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
        mini.full.click()
        self.settle()
        self.assertIsNone(self.window.mini)
        self.assertTrue(self.window.isVisible())
        self.assertIsNotNone(Place.from_text(self.book.setting("mini.place", "")))

    def drag_bar(self, mini: QWidget, to: QPoint) -> None:
        """Drag Mini view's top bar so the window's top-left lands at the screen point ``to``."""
        from PySide6.QtCore import QPointF
        from PySide6.QtGui import QMouseEvent

        bar = present(mini.findChild(QWidget, "miniBar"))
        grab = QPoint(4, 4)
        start = mini.frameGeometry().topLeft() + bar.mapTo(mini, grab)
        end = to + bar.mapTo(mini, grab)
        left, none = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
        for kind, point, button, held in (
            (QMouseEvent.Type.MouseButtonPress, start, left, left),
            (QMouseEvent.Type.MouseMove, end, none, left),
            (QMouseEvent.Type.MouseButtonRelease, end, left, none),
        ):
            local = QPointF(bar.mapFromGlobal(point))
            event = QMouseEvent(
                kind, local, QPointF(point), button, held, Qt.KeyboardModifier.NoModifier
            )
            QApplication.sendEvent(bar, event)

    def test_mini_docks_to_the_side_it_is_let_go_near_or_floats(self) -> None:
        from numbergoup.ui_qt.placement import area_of, screen_of

        self.window.open_mini()
        mini = present(self.window.mini)
        area = area_of(screen_of(mini))
        self.assertEqual(mini.dock, Dock.RIGHT, "it starts on the right")
        self.assertEqual(mini.frameGeometry().right() + 1, area[0] + area[2], "flush to it")
        self.drag_bar(mini, QPoint(area[0] + 10, area[1] + 40))
        self.assertEqual(mini.dock, Dock.LEFT)
        self.assertEqual((mini.x(), mini.y()), (area[0], area[1] + 40), "flush, as high")
        self.assertEqual(self.book.setting("mini.dock", None), "left")
        middle = QPoint(area[0] + (area[2] - mini.width()) // 2, area[1] + 20)
        self.drag_bar(mini, middle)
        self.assertEqual((mini.dock, mini.pos()), (Dock.FREE, middle), "free anywhere else")
        mini.full.click()
        self.settle()
        self.window.open_mini()
        again = present(self.window.mini)
        self.assertEqual((again.dock, again.pos()), (Dock.FREE, middle), "where it was left")

    def test_an_older_corner_keeps_its_side(self) -> None:
        self.book.set_setting("mini.corner", "bottom_left")
        self.window.open_mini()
        self.assertEqual(present(self.window.mini).dock, Dock.LEFT)

    def test_closing_the_mini_window_quits(self) -> None:
        self.window.open_mini()
        mini = present(self.window.mini)
        with mock.patch.object(self.window, "close") as closed:
            mini.close()
            self.settle()
        closed.assert_called_once_with()
        self.assertIsNone(self.window.mini)
        self.assertIsNotNone(Place.from_text(self.book.setting("mini.place", "")))

    def test_mini_views_are_the_phones_and_remembered(self) -> None:
        self.window.open_mini()
        mini = present(self.window.mini)
        self.assertEqual(mini.tasks.view(), "daily")
        self.assertTrue(mini.rows(), "daily tasks are listed")
        mini.tasks.choose("challenges")
        self.assertEqual(self.book.setting("mini.board.view", None), "challenges")
        challenges = {state.task.title for state in self.book.challenges.today()}
        self.assertEqual({row.task.title for row in mini.rows()}, challenges)
        mini.tasks.new_set()
        self.assertIn("challenges", mini.status.text())
        mini.tasks.choose("duties")
        self.assertEqual(mini.tasks.view(), "duties", "Weekly")
        mini.tasks.choose("nonsense")
        self.assertEqual(mini.tasks.view(), "daily", "anything else is Daily")

    def test_mini_undoes_a_task(self) -> None:
        self.log("Make the bed")
        self.window.open_mini()
        mini = present(self.window.mini)
        done = [item for item in today_of(self.book).done if item.title == "Make the bed"]
        mini.tasks.undo(done[0])
        self.settle()
        self.assertFalse(self.book.tasks.find("Make the bed")[0].done_today)

    def test_mini_icons_show_each_page_and_remember_it(self) -> None:
        from numbergoup.ui_qt.budget.panel import BudgetPanel
        from numbergoup.ui_qt.calendar.panel import CalendarPanel
        from numbergoup.ui_qt.editors.journal_panel import JournalPanel
        from numbergoup.ui_qt.editors.notes_panel import NotesPanel
        from numbergoup.ui_qt.quest_board.panel import QuestBoardPanel
        from numbergoup.ui_qt.windows.mini_tabs import KEYS, TASKS

        self.addCleanup(unlock(self.book))
        self.window.open_mini()
        mini = present(self.window.mini)
        self.assertEqual(mini.page, TASKS, "Tasks first")
        self.assertEqual(list(mini.tabs.buttons), list(KEYS))
        self.assertEqual(KEYS[:2], ("tasks", "notes"), "the two used most come first")
        kinds = {
            "notes": NotesPanel,
            "journal": JournalPanel,
            "calendar": CalendarPanel,
            "quest-board": QuestBoardPanel,
            "coffers": BudgetPanel,
        }
        for key, kind in kinds.items():
            mini.tabs.buttons[key].click()
            self.settle()
            self.assertIsInstance(mini.stack.currentWidget(), kind, key)
            self.assertTrue(mini.tabs.buttons[key].isChecked())
        self.assertEqual(self.book.setting("mini.page", None), "coffers")
        mini.full.click()
        self.settle()
        self.window.open_mini()
        again = present(self.window.mini)
        self.assertIsInstance(again.stack.currentWidget(), BudgetPanel, "remembered")

    def test_narrow_pages_put_their_buttons_on_a_row_of_their_own(self) -> None:
        from PySide6.QtWidgets import QLabel

        self.addCleanup(unlock(self.book))
        self.window.open_mini()
        mini = present(self.window.mini)

        def below(page: QWidget, title: str, button: str) -> bool:
            label = next(w for w in page.findChildren(QLabel) if w.text() == title)
            push = next(w for w in page.findChildren(QPushButton) if w.text() == button)
            top = push.mapTo(page, QPoint(0, 0)).y()
            return top >= label.mapTo(page, QPoint(0, label.height())).y()

        mini.show_page("notes")
        self.settle()
        self.assertTrue(below(mini.stack.currentWidget(), "Notes", "Save"))
        mini.show_page("coffers")
        self.settle()
        coffers = mini.stack.currentWidget()
        self.assertTrue(below(coffers, "Free", "+ Out"), "under the free figure")
        mini.show_page("journal")
        self.settle()
        titles = {w.text() for w in mini.stack.currentWidget().findChildren(QLabel)}
        self.assertIn("Journal", titles, "the short title, so the tier badge fits")

    def test_a_note_written_in_mini_is_saved_and_shows_in_full_view(self) -> None:
        from numbergoup.ui_qt.editors.notes_panel import NotesPanel

        self.window.open_mini()
        mini = present(self.window.mini)
        mini.show_page("notes")
        notes = mini.stack.currentWidget()
        self.assertIsInstance(notes, NotesPanel)
        assert isinstance(notes, NotesPanel)
        QTest.keyClicks(notes._title, "Shopping")
        mini.show_page("tasks")  # going to another page saves it
        self.assertEqual([note.title for note in self.book.notes.all()], ["Shopping"])
        self.book.notes.save(self.book.notes.all()[0].id, "Shopping list", [], NoteColour.BLUE)
        mini.show_page("notes")
        saved = notes.saved_cards()
        self.assertEqual([card.note.title for card in saved], ["Shopping list"])
        self.assertTrue(saved[0].isVisibleTo(notes), "saved notes show under the note")
        mini.full.click()
        self.settle()
        self.assertEqual(
            [card.note.title for card in present(self.window.panels).notes.saved_cards()],
            ["Shopping list"],
        )

    def test_a_bullet_written_in_mini_is_kept_when_it_closes(self) -> None:
        from numbergoup.ui_qt.editors.journal_panel import JournalPanel

        self.window.open_mini()
        mini = present(self.window.mini)
        mini.show_page("journal")
        journal = mini.stack.currentWidget()
        assert isinstance(journal, JournalPanel)
        journal.editor.add_at_end()
        QTest.keyClicks(journal.editor.rows[-1].text, "Slept well")
        mini.full.click()  # closing saves it at once, without waiting for the pause
        self.settle()
        texts = [entry.text for entry in self.book.journal.entries_on(self.book.today())]
        self.assertEqual(texts, ["Slept well"])

    def test_the_calendar_goes_to_full_view_and_locked_pages_offer_the_unlock(self) -> None:
        from numbergoup.ui_qt.budget.panel import BudgetPanel

        self.window.open_mini()  # a new profile has the free version: the Coffers are locked
        mini = present(self.window.mini)
        mini.show_page("coffers")
        page = mini.stack.currentWidget()
        self.assertNotIsInstance(page, BudgetPanel)
        button = next(b for b in page.findChildren(QPushButton) if b.text() == "Unlock…")
        with mock.patch.object(self.window, "open_licence") as open_licence:
            button.click()
        open_licence.assert_called_once()
        self.addCleanup(unlock(self.book))
        self.assertIsInstance(mini.stack.currentWidget(), BudgetPanel)
        with mock.patch.object(self.window, "open_calendar") as open_calendar:
            mini.panel_host.open_calendar()
        open_calendar.assert_called_once()
        self.assertIsNone(self.window.mini, "the full calendar is in the full window")
        self.assertTrue(self.window.isVisible())


if __name__ == "__main__":
    unittest.main()
