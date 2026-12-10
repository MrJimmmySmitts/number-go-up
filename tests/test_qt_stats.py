"""Tests for the stats on the desktop, the stacked cards, Start fresh and the survey's ideas."""

from __future__ import annotations

import os
import sys
import tempfile
import time
import unittest
from contextlib import AbstractContextManager
from datetime import UTC, date, datetime
from pathlib import Path
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtWidgets import QApplication, QLabel, QMenu, QMessageBox, QWidget
    from qt_fakes import choosing, qt_app
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from checks import add_default_tasks, of_type, present
from sealbox.keys import ScryptCost

from numbergoup.domain.categories import Category
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book

try:
    from numbergoup.ui_qt import start_fresh as fresh_module
    from numbergoup.ui_qt.character import CharacterStrip
    from numbergoup.ui_qt.gallery import board as board_module
    from numbergoup.ui_qt.gallery.board import GalleryBoard
    from numbergoup.ui_qt.gallery.carousel import MAX_ROWS, Carousel, rows_for
    from numbergoup.ui_qt.gallery.task_card import TaskCard
    from numbergoup.ui_qt.routine.survey import SurveyPage, idea_columns
except ImportError:  # no PySide6
    fresh_module = None  # type: ignore[assignment]

CHEAP = ScryptCost(n=2**10)
TODAY = date(2026, 12, 10)


def answering(button_role: QMessageBox.ButtonRole) -> AbstractContextManager[object]:
    """Patch Start fresh's ``QMessageBox`` so asking picks the button with ``button_role``."""

    class Answering(QMessageBox):
        def exec(self) -> int:  # type: ignore[override] # never shown in a test
            return 0

        def clickedButton(self) -> object:  # type: ignore[override]
            return next(b for b in self.buttons() if self.buttonRole(b) == button_role)

    return mock.patch.object(fresh_module, "QMessageBox", Answering)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class QtStatTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def setUp(self) -> None:
        from numbergoup.ui_qt.app import MainWindow

        self._dir = tempfile.TemporaryDirectory()
        store = ProfileStore(Path(self._dir.name), cost=CHEAP)
        database, _ = store.create("Jim", "correct horse")
        self.book = Book(
            database, clock=lambda: TODAY, now=lambda: datetime(2026, 12, 10, 12, tzinfo=UTC)
        )
        add_default_tasks(self.book)
        self.window = MainWindow(self.book)
        self.window.resize(1440, 900)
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

    def daily(self) -> GalleryBoard:
        boards = [
            board
            for board in self.window.findChildren(GalleryBoard)
            if board.kind == GalleryBoard.DAILY
        ]
        return boards[0]

    # ----- cards -----

    def test_a_card_shows_its_stats_and_its_category(self) -> None:
        task = self.book.tasks.add("Cook a big stew", Rarity.COMMON, [Skill.HEARTH, Skill.VIGOUR])
        state = next(s for s in self.book.tasks.states() if s.task.id == task.id)
        card = TaskCard(self.window, state)
        self.addCleanup(card.deleteLater)
        self.assertEqual(card.emblems.skills, (Skill.VIGOUR, Skill.HEARTH))
        self.assertIn("Vigour", card.emblems.toolTip())
        labels = [label.text() for label in card.findChildren(QLabel)]
        self.assertIn(Category.COOKING.glyph, labels)
        card.grab()  # paints the emblems without fault

    def test_rows_fit_the_height(self) -> None:
        self.assertEqual(rows_for(100), 1)
        self.assertEqual(rows_for(268), 2)
        self.assertEqual(rows_for(5000), MAX_ROWS)

    def test_a_tall_carousel_stacks_its_cards_and_needs_fewer_pages(self) -> None:
        carousel = Carousel(stack=True)
        self.addCleanup(carousel.deleteLater)
        cards = []
        for _ in range(24):
            card = QWidget()
            card.setMinimumHeight(120)
            cards.append(card)
            carousel.add(card)
        carousel.resize(900, 200)
        carousel.show()
        self.settle()
        short_pages = carousel.pages
        self.assertEqual(carousel.rows, 1)
        carousel.resize(900, 600)
        self.settle()
        self.assertGreater(carousel.rows, 1)
        self.assertLess(carousel.pages, short_pages)
        self.assertEqual(carousel.widgets(), cards, "every card, in order, after restacking")
        message = QLabel("All done for today!")
        carousel.add(message, card=False)
        self.assertEqual(carousel.widgets()[-1], message)
        carousel.clear()
        self.assertEqual(carousel.widgets(), [])

    # ----- choosing stats -----

    def test_the_new_task_window_guesses_stats_and_lets_you_choose(self) -> None:
        dialog = self.window.new_task("Go for a run with friends")
        self.assertIn(Skill.MIGHT, dialog.skills())
        dialog.toggle_skill(Skill.SPIRIT)
        self.assertIn(Skill.SPIRIT, dialog.skills())
        for skill in dialog.skills():
            if skill is not Skill.SPIRIT:
                dialog.toggle_skill(skill)
        self.assertEqual(dialog.skills(), (Skill.SPIRIT,))
        dialog.toggle_skill(Skill.SPIRIT)
        self.assertEqual(dialog.skills(), (Skill.SPIRIT,), "the last stat stays on")
        dialog.add()
        added = self.book.tasks.find("Go for a run with friends")[0].task
        self.assertEqual(added.skills, (Skill.SPIRIT,))

    def test_the_task_menu_changes_its_stats(self) -> None:
        from numbergoup.ui_qt.task_menu import build_task_menu

        task = self.book.tasks.add("Sketch the cat", Rarity.COMMON, [Skill.SPIRIT])
        state = next(s for s in self.book.tasks.states() if s.task.id == task.id)
        menu = build_task_menu(self.window, state)
        stats = of_type(next(a for a in menu.actions() if a.text() == "Stats").menu(), QMenu)
        own = next(a for a in stats.actions() if a.text().startswith("Spirit"))
        self.assertTrue(own.isChecked())
        self.assertFalse(own.isEnabled(), "a task keeps at least one stat")
        next(a for a in stats.actions() if a.text().startswith("Kinship")).trigger()
        changed = next(s for s in self.book.tasks.states() if s.task.id == task.id).task
        self.assertEqual(changed.skills, (Skill.SPIRIT, Skill.KINSHIP))

    def test_the_character_sheet_shows_each_stats_level(self) -> None:
        strip = present(next(iter(self.window.findChildren(CharacterStrip)), None))
        self.assertEqual(strip.stats.labels[Skill.MIGHT].text(), "MGT 1")
        task = self.book.tasks.add("Lift heavy things", Rarity.LEGENDARY, [Skill.MIGHT])
        self.book.tasks.log(task.id)
        for _ in range(4):
            self.book.tasks.undo_log(task.id)
            self.book.tasks.log(task.id)
        strip.refresh(animate=False)
        self.assertEqual(
            strip.stats.labels[Skill.MIGHT].text(),
            f"MGT {self.book.progress.stats()[Skill.MIGHT].level}",
        )

    # ----- starting fresh -----

    def test_start_fresh_asks_then_clears_and_opens_the_survey(self) -> None:
        daily = self.daily()
        count = len(self.book.tasks.states())
        with answering(QMessageBox.ButtonRole.RejectRole), choosing(board_module, "Start fresh"):
            daily.more.click()
        self.assertEqual(len(self.book.tasks.states()), count, "kept when you say no")
        self.assertFalse(self.window.survey_open)
        with answering(QMessageBox.ButtonRole.AcceptRole), choosing(board_module, "Start fresh"):
            daily.more.click()
        self.settle()
        self.assertEqual(self.book.tasks.states(), [])
        self.assertTrue(self.window.survey_open)
        self.assertIn(f"Cleared {count:,} tasks", present(self.window._status).text())

    def test_the_warning_says_what_stays(self) -> None:
        text = fresh_module.warning(850)
        self.assertIn("850 tasks", text)
        self.assertIn("level, stats, XP, coin and Records stay", text)
        self.assertIn("1 task ", fresh_module.warning(1))

    # ----- category names and the music -----

    def test_category_names_show_whole_in_menus_and_old_words_still_find_them(self) -> None:
        for category in Category:
            self.assertNotIn("&", category.label, "Qt would hide it as a shortcut marker")
        found = {state.task.category for state in self.book.tasks.find("fitness")}
        self.assertIn(Category.FITNESS, found)
        self.assertEqual(Category.FITNESS.label, "Health")

    def test_the_settings_menu_switches_the_music_and_sets_its_volume(self) -> None:
        from numbergoup.music import DEFAULT_MUSIC_VOLUME
        from numbergoup.ui_qt.square.settings_menu import SettingsButton

        settings = present(next(iter(self.window.findChildren(SettingsButton)), None))
        music = self.window.music
        self.assertEqual(music.volume, DEFAULT_MUSIC_VOLUME)
        self.assertTrue(music.enabled)
        self.assertEqual(settings.music.action.text(), "♫  Music on")
        settings.music.action.trigger()
        self.assertFalse(music.enabled)
        self.assertFalse(self.book.setting("music", True))
        self.assertEqual(settings.music.action.text(), "♫  Music off")
        settings.music.volume.setValue(60)
        self.assertTrue(music.enabled, "turning it up switches it back on")
        self.assertEqual(music.volume, 60)
        self.assertEqual(self.book.setting("music.volume", 0), 60)
        settings.music.volume.setValue(0)
        self.assertFalse(settings.music.on)
        settings.music.action.trigger()
        self.assertTrue(settings.music.on, "back on, at a quiet level")
        self.assertGreater(music.volume, 0)

    # ----- the survey's ideas -----

    def test_a_wide_survey_shows_more_columns_of_ideas(self) -> None:
        self.assertEqual(idea_columns(400), 2)
        self.assertEqual(idea_columns(5000), 5)
        self.book.tasks.clear_all()
        self.window.open_survey("every_day")
        self.settle()
        page = present(next(iter(self.window.findChildren(SurveyPage)), None))
        page.resize(1400, 800)
        self.settle()
        self.assertEqual(page.idea_columns, idea_columns(1400))
        page.resize(600, 800)
        self.settle()
        self.assertEqual(page.idea_columns, 2)


if __name__ == "__main__":
    unittest.main()
