"""Tests for the tooltips: their themed look, and what the read-only parts explain."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtWidgets import QApplication, QLabel, QWidget
    from qt_fakes import qt_app
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from checks import add_default_tasks, present
from sealbox.keys import ScryptCost

from numbergoup.design import roles
from numbergoup.domain.progress import next_title
from numbergoup.palette import Background, Highlight, theme
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.wording.item_cards import CATEGORY_FLAVOUR

try:
    from numbergoup.ui_qt.character import CharacterStrip
    from numbergoup.ui_qt.gallery.task_card import TaskCard
    from numbergoup.ui_qt.style import stylesheet, tooltip_stylesheet
    from numbergoup.ui_qt.widgets.hold_orb import HoldOrb
    from numbergoup.ui_qt.widgets.level_badge import LevelBadge
    from numbergoup.ui_qt.widgets.pill import Pill
    from numbergoup.ui_qt.widgets.tip import card as tip_card
except ImportError:  # no PySide6
    pass

CHEAP = ScryptCost(n=2**10)
TODAY = date(2026, 12, 10)


class RankTests(unittest.TestCase):
    def test_the_next_rank_and_its_level(self) -> None:
        self.assertEqual(next_title(1), (3, "Apprentice"))
        self.assertEqual(next_title(3), (5, "Journeyman"))
        self.assertIsNone(next_title(25), "Legend is the top")


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class TooltipLookTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def test_an_item_card_colours_each_part_and_escapes_its_words(self) -> None:
        palette = theme(Background.MIDNIGHT, Highlight.ARCANE)
        text = tip_card(
            palette,
            "Strength <b>",
            kind="Stat",
            details=("1 & 2",),
            effects=("+10 XP",),
            hint="Hold it.",
            flavour="Strong arms.",
        )
        self.assertIn(f"color: {roles(palette).accent_text}", text, "the title, in the highlight")
        self.assertIn(f'color: {palette.green};">+10 XP', text, "effects in green")
        self.assertIn(f"color: {palette.amber}; font-style: italic;", text, "flavour in gold")
        self.assertIn("Strength &lt;b&gt;", text)
        self.assertIn("1 &amp; 2", text)
        self.assertNotIn("<b>Strength <b>", text)
        parts = ("Strength", "Stat", "1 &amp;", "+10", "Hold", "Strong")
        lines = [text.index(part) for part in parts]
        self.assertEqual(lines, sorted(lines), "title, kind, details, effects, hint, flavour")

    def test_tooltips_take_the_themes_surface_and_highlight(self) -> None:
        for background in Background:
            for highlight in Highlight:
                palette = theme(background, highlight)
                sheet = tooltip_stylesheet(palette)
                with self.subTest(background=background.value, highlight=highlight.value):
                    self.assertIn(f"background: {palette.raised}", sheet)
                    self.assertIn(f"color: {palette.text}", sheet)
                    self.assertIn("border: 1px solid", sheet)
        palette = theme(Background.SEA, Highlight.EMERALD)
        self.assertIn(tooltip_stylesheet(palette), stylesheet(palette), "every page has it")


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class ExplainedPartsTests(unittest.TestCase):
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
        self.book = Book(
            database, clock=lambda: TODAY, now=lambda: datetime(2026, 12, 10, 12, tzinfo=UTC)
        )
        add_default_tasks(self.book)
        self.book.tasks.log(self.book.tasks.states()[0].task.id)
        self.window = MainWindow(self.book)
        self.window.resize(1440, 900)
        self.window.show()
        self.app.processEvents()
        self.addCleanup(self.window.close)

    def strip(self) -> CharacterStrip:
        return present(next(iter(self.window.findChildren(CharacterStrip)), None))

    def test_the_character_explains_its_level_streak_and_xp(self) -> None:
        strip = self.strip()
        character = self.book.progress.character()
        badge = present(strip.findChild(LevelBadge)).toolTip()
        self.assertIn(f"Level {character.level}", badge)
        self.assertIn(f"{character.needed - character.into:,} XP to level", badge)
        self.assertIn("Next rank: Apprentice, at level 3", badge)
        pills = {pill.text(): pill.toolTip() for pill in strip.findChildren(Pill)}
        streak = next(t for text, t in pills.items() if "streak" in text)
        self.assertIn("Days in a row", streak)
        xp = next(label for label in strip.findChildren(QLabel) if label.text().endswith(" XP"))
        self.assertEqual(xp.toolTip(), badge, "the XP figure shows the level's card too")

    def test_each_stat_explains_what_trains_it(self) -> None:
        tips = [w.toolTip() for w in self.strip().stats.findChildren(QWidget) if w.toolTip()]
        self.assertEqual(len(tips), 6, "one for each stat")
        self.assertTrue(all("Trained by" in t and "XP to level" in t for t in tips))

    def test_a_task_card_explains_its_reward_rarity_and_hold(self) -> None:
        cards = self.window.findChildren(TaskCard)
        card = next(c for c in cards if not c.done)
        text = card.toolTip()
        self.assertIn(f"+{card.state.reward} XP", text)
        self.assertIn("coin", text.lower())
        self.assertIn(f"{card.task.rarity.label} ", text, "its rarity, in the kind line")
        self.assertIn("Hold until the ring fills", text)
        self.assertIn(CATEGORY_FLAVOUR[card.task.category].replace("'", "&#x27;"), text)
        for part in [*card.findChildren(Pill), present(card.findChild(HoldOrb))]:
            self.assertEqual(part.toolTip(), "", "one card for the whole task, not one per part")
        done = TaskCard(self.window, replace(card.state, done_today=True))
        self.addCleanup(done.deleteLater)
        self.assertIn("Done today", done.toolTip())
        self.assertIn(" XP earned", done.toolTip())

    def test_a_tip_shows_in_the_theme_not_its_widgets_colours(self) -> None:
        from PySide6.QtCore import QEvent
        from PySide6.QtGui import QColor, QHelpEvent
        from PySide6.QtWidgets import QToolTip

        from numbergoup.ui_qt.widgets.tip import ThemedTips

        tips = ThemedTips()
        self.app.installEventFilter(tips)
        self.addCleanup(lambda: self.app.removeEventFilter(tips))
        self.addCleanup(QToolTip.hideText)
        card = next(iter(self.window.findChildren(TaskCard)))
        pill = card.findChildren(Pill)[0]  # styled in its own colours; shows the card's tip
        centre = pill.rect().center()
        QApplication.sendEvent(
            pill, QHelpEvent(QEvent.Type.ToolTip, centre, pill.mapToGlobal(centre))
        )
        self.app.processEvents()
        label = next(
            w
            for w in self.app.topLevelWidgets()
            if isinstance(w, QLabel) and w.objectName() == "qtooltip_label" and w.isVisible()
        )
        self.assertEqual(label.text(), card.toolTip())
        corner = label.grab().toImage().pixelColor(3, 3)  # inside the border, outside the text
        self.assertEqual(corner.name(), QColor(self.window.colours.raised).name())

    def test_the_title_bar_explains_the_coin_and_today(self) -> None:
        bar = present(self.window.title_bar)
        self.assertIn("to spend", bar.coin.toolTip())
        self.assertIn("Today", bar.info.toolTip())


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class PanelTipsTests(unittest.TestCase):
    """The Coffers, Calendar, journal and Quest Board explain their figures."""

    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def setUp(self) -> None:
        self.palette = theme(Background.MIDNIGHT, Highlight.GOLD)

    def test_a_goal_explains_what_is_saved_and_the_pace(self) -> None:
        from numbergoup.domain.goals import Goal, GoalProgress
        from numbergoup.ui_qt.budget.goal_card import GoalCard

        progress = GoalProgress(Goal(1, "Bike <new>", 30000), saved=12000, this_month=2000)
        card = GoalCard(progress, TODAY, lambda _goal: None, lambda _at, _goal: None, self.palette)
        self.addCleanup(card.deleteLater)
        self.assertIn("Bike &lt;new&gt;", card.toolTip())
        self.assertIn("Put in this month: 20.00", card.toolTip())
        self.assertIn("40% saved", card.toolTip())
        self.assertIn("to go", card.toolTip())
        card.set_compact(True)
        self.assertIn("to go", card.toolTip(), "the pace moves into the card's tip when small")

    def test_a_calendar_day_says_what_its_marks_mean(self) -> None:
        from numbergoup.domain.calendar import CalendarDay
        from numbergoup.ui_qt.calendar.day_cell import day_tip

        day = CalendarDay(TODAY, due=("Bins",), done=("Walk", "Read"), bullets=3)
        text = day_tip(day, [("9:00 Dentist", False)], self.palette)
        self.assertIn("Thursday 10 December", text)
        self.assertIn("9:00 Dentist", text)
        self.assertIn("1 weekly duty due", text)
        self.assertIn("2 tasks done", text)
        self.assertIn("Written in the journal", text)
        self.assertIn("Nothing on yet", day_tip(CalendarDay(TODAY), [], self.palette))

    def test_a_quest_explains_its_progress_and_rewards(self) -> None:
        from numbergoup.domain.quest_board import STEP_XP
        from numbergoup.ui_qt.quest_board.quest_row import QuestRow
        from numbergoup.ui_qt.quest_board.step_row import StepRow

        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        database, _ = ProfileStore(Path(folder.name), cost=CHEAP).create("Jim", "horse staple")
        book = Book(database, clock=lambda: TODAY)
        quest = book.quest_board.create("Open the cart")
        book.quest_board.add_step(quest.quest.id, "Buy a cart")
        state = book.quest_board.quest(quest.quest.id)
        row = QuestRow(state, lambda _id: None, self.palette)
        self.addCleanup(row.deleteLater)
        self.assertIn("0 of 1 step", row.toolTip())
        self.assertIn(f"+{STEP_XP} XP a step", row.toolTip())
        step = StepRow(
            state.steps[0], lambda _row, _done: None, lambda _at, _s: None, self.palette
        )
        self.addCleanup(step.deleteLater)
        self.assertIn("Tick it off", step.box.toolTip())
        database.close()
