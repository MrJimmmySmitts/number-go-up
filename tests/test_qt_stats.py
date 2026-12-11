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
    from qt_fakes import qt_app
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
    from numbergoup.ui_qt.gallery.board import GalleryBoard
    from numbergoup.ui_qt.gallery.card_grid import GAP, CardGrid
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
        task = self.book.tasks.add(
            "Cook a big stew", Rarity.COMMON, [Skill.DEXTERITY, Skill.CONSTITUTION]
        )
        state = next(s for s in self.book.tasks.states() if s.task.id == task.id)
        card = TaskCard(self.window, state)
        self.addCleanup(card.deleteLater)
        self.assertEqual(card.emblems.skills, (Skill.DEXTERITY, Skill.CONSTITUTION))
        self.assertIn("Trains Dexterity and Constitution (its XP is shared)", card.toolTip())
        labels = [label.text() for label in card.findChildren(QLabel)]
        self.assertIn(Category.COOKING.glyph, labels)
        card.grab()  # paints the emblems without fault

    def grid_of(self, count: int, width: int, height: int) -> tuple[CardGrid, list[QWidget]]:
        """Return a shown grid of ``count`` blank cards, ``width`` by ``height``."""
        grid = CardGrid(least_width=240, most_width=400, card_height=112)
        self.addCleanup(grid.deleteLater)
        cards = [QWidget() for _ in range(count)]
        for card in cards:
            grid.add(card)
        grid.resize(width, height)
        grid.show()
        self.settle()
        return grid, cards

    def test_a_grid_fills_its_width_evenly_with_no_space_left_at_the_side(self) -> None:
        grid, cards = self.grid_of(5, 900, 300)
        self.assertEqual(grid.columns, 3, "as many as fit at the least width")
        width = grid.card_width()
        self.assertEqual({card.width() for card in cards[:3]}, {width}, "one width for all")
        right = cards[2].geometry().right() + 1
        self.assertGreater(right, grid.area.width() - grid.columns, "the row reaches the edge")
        self.assertEqual(cards[3].x(), 0, "the next row starts at the left")
        self.assertEqual(cards[3].y(), cards[0].height() + GAP)
        self.assertEqual(grid.pages, 1)

    def test_a_grid_takes_as_many_rows_as_fit_and_pages_the_rest(self) -> None:
        grid, cards = self.grid_of(24, 900, 300)
        self.assertEqual(grid.rows, 2)
        self.assertEqual(grid.pages, 4, "24 cards, 6 a page")
        self.assertTrue(grid.ahead.isVisible())
        self.assertFalse(grid.back.isEnabled(), "nothing before the first page")
        showing = [card for card in cards if card.isVisible()]
        self.assertEqual(showing, cards[:6])
        grid.step(1)
        self.assertEqual([card for card in cards if card.isVisible()], cards[6:12])
        grid.resize(900, 700)
        self.settle()
        self.assertGreater(grid.rows, 2)
        self.assertLess(grid.pages, 4, "taller: fewer pages")
        self.assertEqual(grid.widgets(), cards, "every card, in order")

    def test_a_grid_squeezes_its_cards_into_a_short_panel_and_keeps_messages_apart(self) -> None:
        grid, cards = self.grid_of(2, 900, 90)
        self.assertLessEqual(cards[0].height(), grid.area.height(), "no card runs past the edge")
        message = QLabel("All done for today!")
        grid.add(message, card=False)
        self.assertEqual(grid.widgets()[-1], message)
        self.assertEqual(grid.pages, 2, "a message takes a row of its own")
        grid.clear()
        self.assertEqual(grid.widgets(), [])
        self.assertEqual(grid.pages, 1)

    def test_the_character_puts_its_stats_under_it_when_there_is_no_room_beside(self) -> None:
        strip = present(next(iter(self.window.findChildren(CharacterStrip)), None))
        self.assertTrue(strip.side_by_side(1600))
        self.assertFalse(strip.side_by_side(400))

    def test_the_character_fills_a_wide_panel(self) -> None:
        from PySide6.QtCore import QSize
        from PySide6.QtGui import QResizeEvent

        from numbergoup.ui_qt.character import BADGE, BADGE_ROOMY, BAR_WIDTH
        from numbergoup.ui_qt.widgets.glide_bar import GlideBar
        from numbergoup.ui_qt.widgets.level_badge import LevelBadge

        strip = present(next(iter(self.window.findChildren(CharacterStrip)), None))
        badge = present(strip.findChild(LevelBadge))
        (bar,) = [b for b in strip.findChildren(GlideBar) if not strip.stats.isAncestorOf(b)]
        for width, roomy in ((2400, True), (400, False), (2400, True)):
            with self.subTest(width=width):
                strip.resize(width, 300)
                QApplication.sendEvent(strip, QResizeEvent(QSize(width, 300), QSize()))
                layout = strip.layout()
                assert layout is not None
                layout.activate()
                self.assertEqual(badge.width(), BADGE_ROOMY if roomy else BADGE)
                if roomy:
                    self.assertGreater(bar.width(), BAR_WIDTH, "the XP bar widens")
                    stats = strip.stats.geometry()
                    self.assertGreater(stats.right(), width * 0.85, "the stats reach the edge")

    # ----- choosing stats -----

    def test_the_new_task_window_guesses_stats_and_lets_you_choose(self) -> None:
        dialog = self.window.new_task("Go for a run with friends")
        self.assertIn(Skill.STRENGTH, dialog.skills())
        dialog.toggle_skill(Skill.WISDOM)
        self.assertIn(Skill.WISDOM, dialog.skills())
        for skill in dialog.skills():
            if skill is not Skill.WISDOM:
                dialog.toggle_skill(skill)
        self.assertEqual(dialog.skills(), (Skill.WISDOM,))
        dialog.toggle_skill(Skill.WISDOM)
        self.assertEqual(dialog.skills(), (Skill.WISDOM,), "the last stat stays on")
        dialog.add()
        added = self.book.tasks.find("Go for a run with friends")[0].task
        self.assertEqual(added.skills, (Skill.WISDOM,))

    def test_the_task_menu_changes_its_stats(self) -> None:
        from numbergoup.ui_qt.task_menu import build_task_menu

        task = self.book.tasks.add("Sketch the cat", Rarity.COMMON, [Skill.WISDOM])
        state = next(s for s in self.book.tasks.states() if s.task.id == task.id)
        menu = build_task_menu(self.window, state)
        stats = of_type(next(a for a in menu.actions() if a.text() == "Stats").menu(), QMenu)
        own = next(a for a in stats.actions() if a.text().startswith("Wisdom"))
        self.assertTrue(own.isChecked())
        self.assertFalse(own.isEnabled(), "a task keeps at least one stat")
        next(a for a in stats.actions() if a.text().startswith("Charisma")).trigger()
        changed = next(s for s in self.book.tasks.states() if s.task.id == task.id).task
        self.assertEqual(changed.skills, (Skill.WISDOM, Skill.CHARISMA))

    def test_the_character_sheet_shows_each_stats_level(self) -> None:
        strip = present(next(iter(self.window.findChildren(CharacterStrip)), None))
        self.assertEqual(strip.stats.labels[Skill.STRENGTH].text(), "Strength", "named in full")
        self.assertEqual(strip.stats.levels[Skill.STRENGTH].text(), "Lv 1")
        task = self.book.tasks.add("Lift heavy things", Rarity.LEGENDARY, [Skill.STRENGTH])
        self.book.tasks.log(task.id)
        for _ in range(4):
            self.book.tasks.undo_log(task.id)
            self.book.tasks.log(task.id)
        strip.refresh(animate=False)
        self.assertEqual(
            strip.stats.levels[Skill.STRENGTH].text(),
            f"Lv {self.book.progress.stats()[Skill.STRENGTH].level}",
        )

    # ----- starting fresh -----

    def test_start_fresh_asks_then_clears_and_opens_the_survey(self) -> None:
        daily = self.daily()
        count = len(self.book.tasks.states())
        with answering(QMessageBox.ButtonRole.RejectRole):
            daily.more.click()
        self.assertEqual(len(self.book.tasks.states()), count, "kept when you say no")
        self.assertFalse(self.window.survey_open)
        with answering(QMessageBox.ButtonRole.AcceptRole):
            daily.more.click()
        self.settle()
        self.assertEqual(self.book.tasks.states(), [])
        self.assertTrue(self.window.survey_open)
        self.assertIn(f"Cleared {count:,} tasks", present(self.window._status).text())

    def test_add_tasks_offers_a_fresh_start_too(self) -> None:
        from numbergoup.ui_qt.routine.panel import RoutinePanel

        panel = of_type(self.window.findChild(RoutinePanel), RoutinePanel)
        self.assertIn("Start fresh", panel.fresh.text())
        with answering(QMessageBox.ButtonRole.AcceptRole):
            panel.fresh.click()
        self.settle()
        self.assertEqual(self.book.tasks.states(), [])
        self.assertTrue(self.window.survey_open)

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
        # The window's layout may give the page a little more or less than asked (fonts
        # differ between systems), so check against the width it really has.
        page.resize(1400, 800)
        self.settle()
        wide = page.idea_columns
        self.assertEqual(wide, idea_columns(page.width()))
        page.resize(600, 800)
        self.settle()
        self.assertEqual(page.idea_columns, idea_columns(page.width()))
        self.assertLessEqual(page.idea_columns, wide, "narrower: no more columns")


if __name__ == "__main__":
    unittest.main()
