"""Tests for Magical Locks' page: clicks, seals, sizes opened by wins, best times, offscreen."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from arcadeshell.qt.view import HOLD_MS
    from PySide6.QtCore import QEvent, QPoint, Qt
    from PySide6.QtGui import QHelpEvent
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QToolTip
    from qt_fakes import qt_app
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from arcadekit.core import Phase
from checks import present
from magicallocks.embed import Controls
from magicallocks.guided import GuidedLock
from magicallocks.lock import Lock, Size
from magicallocks.tips import LIVES_TIP, TRAPS_TIP, UNOPENED
from magicallocks.vaultlesson import PracticeVault
from sealbox.keys import ScryptCost

from numbergoup.games.cabinets import Cabinet
from numbergoup.profiles import ProfileStore
from numbergoup.service.arcade import variant_setting
from numbergoup.service.book import Book
from numbergoup.shelf.locks_controls import LocksControls
from numbergoup.shelf.mines import VAULT
from numbergoup.storage.database import Database

CHEAP = ScryptCost(n=2**10)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class LocksPageTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def setUp(self) -> None:
        from numbergoup.ui_qt.app import MainWindow

        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        database, _ = ProfileStore(Path(self._dir.name), cost=CHEAP).create("Jim", "correct horse")
        self.book = Book(database)
        if self._testMethodName != "test_a_new_player_starts_at_the_tutorial":
            self.returning(database)
        self.window = MainWindow(self.book)
        self.window.resize(1600, 1000)
        self.window.show()
        self.addCleanup(lambda: self.window.close() if self.window.isVisible() else None)
        self.app.processEvents()
        self.window.open_game(Cabinet.MINES)
        self.app.processEvents()
        self.page = present(self.window.pages).game
        self.view = self.page.view

    def returning(self, database: Database) -> None:
        """Be back after ten trinkets won, with the padlock last picked."""
        with database.transaction():
            for _ in range(10):
                self.book.arcade.finish(Cabinet.MINES, 0, "trinket.standard", 60.0, won=True)
        self.book.set_setting(variant_setting(Cabinet.MINES), "beginner.standard")

    def game(self) -> Lock:
        game = self.view.game
        assert isinstance(game, Lock)
        return game

    def at(self, cell: tuple[int, int]) -> QPoint:
        point = self.view.fit().to_screen(cell[0] + 0.5, cell[1] + 0.5)
        return QPoint(round(point[0]), round(point[1]))

    def ready(self) -> None:
        """Give the game the keyboard and carry on, as a player looking at it would.

        The view pauses when it loses focus, and a click on a paused game only carries
        on; a busy test machine can move focus at any time (CI did, failing a hold).
        """
        self.view.setFocus()
        self.view.set_paused(False)

    def click(self, cell: tuple[int, int], *, right: bool = False) -> None:
        self.ready()
        button = Qt.MouseButton.RightButton if right else Qt.MouseButton.LeftButton
        QTest.mouseClick(self.view, button, pos=self.at(cell))

    def choose(self, choice: LocksControls) -> None:
        """Pick Magical Locks' controls in the Settings menu."""
        present(self.window.title_bar).settings.controls.actions[choice].trigger()

    def hold(self, cell: tuple[int, int]) -> None:
        """Hold the click on a trap at ``cell`` until it goes off, as a held finger does.

        It waits for the trap, not for a fixed time: the hold's timer may fire late on a
        busy machine, and a release before it is a click, which seals instead.
        """
        self.ready()
        game = self.game()
        lives = game.lives
        QTest.mousePress(self.view, Qt.MouseButton.LeftButton, pos=self.at(cell))
        for _ in range(HOLD_MS // 10):  # at most ten times the hold's time
            QTest.qWait(50)
            if sprung := game.over or game.lives != lives:
                break
        QTest.mouseRelease(self.view, Qt.MouseButton.LeftButton, pos=self.at(cell))
        self.assertTrue(sprung, "the held click sprang the trap")

    def status(self) -> str:
        return present(self.window._status).text()

    def pick_size(self, key: str) -> None:
        """Pick a size from the list, as a player does (more sizes than buttons fit)."""
        sizes = present(self.page.bar.variant_list)
        sizes.setCurrentIndex(sizes.findData(key))
        sizes.activated.emit(sizes.currentIndex())

    def pick_mode(self, key: str) -> None:
        """Pick a mode, ``classic`` or ``vault``, from the first list."""
        modes = present(self.page.bar.pickers.group_list)
        modes.setCurrentIndex(modes.findData(key))
        modes.activated.emit(modes.currentIndex())

    def pick_difficulty(self, key: str) -> None:
        """Pick a difficulty (``""`` is Hardcore's key) from its list."""
        levels = present(self.page.bar.pickers.mode_list)
        levels.setCurrentIndex(levels.findData(key))
        levels.activated.emit(levels.currentIndex())

    def hardcore(self) -> None:
        """Play Hardcore: one trap, and it's over (as before there were modes)."""
        self.pick_difficulty("")

    def test_a_new_player_starts_at_the_tutorial(self) -> None:
        present(self.page.locks_tour.tour).card.skip.click()  # (the tour of the modes comes first)
        self.app.processEvents()
        self.assertIsInstance(self.game(), GuidedLock)
        self.assertEqual(self.view.variant, "tutorial.standard")
        self.window.close_game()
        self.window.open_game(Cabinet.MINES)
        self.assertEqual(self.view.variant, "tutorial.standard", "left halfway: there again")
        for cell in self.game().cells():
            if cell not in self.game().traps:
                self.game().dissipate(cell)
        self.view.tick(0.01)
        self.window.close_game()
        self.window.open_game(Cabinet.MINES)
        self.assertEqual(self.view.variant, VAULT, "learnt: on to The Vault")

    def test_it_opens_at_the_padlock_picked_last_with_the_traps_counter(self) -> None:
        self.assertEqual(
            (self.game().size, self.view.variant), (Size.PADLOCK, "beginner.standard")
        )
        self.assertIn("Magical Locks", self.page.title.text())
        self.assertEqual(self.page.bar.score_caption.text(), "TRAPS LEFT")
        self.assertEqual(self.page.bar.score.text(), "10")
        self.assertEqual(self.page.bar.best_caption.text(), "BEST TIME")
        self.assertEqual(self.page.bar.best.text(), "–")
        sizes = present(self.page.bar.variant_list)
        self.assertEqual([sizes.itemData(i) for i in range(sizes.count())],
                         ["tutorial", *(size.key for size in Size if size is not Size.ANCIENTS)],
                         "the vault is a mode of its own")  # fmt: skip
        self.assertEqual(sizes.currentData(), "beginner")
        levels = present(self.page.bar.pickers.mode_list)
        self.assertEqual([levels.itemData(i) for i in range(levels.count())],
                         ["standard", "zen", ""])  # fmt: skip
        self.assertEqual(levels.currentText(), "Standard")
        self.assertEqual(self.page.bar.status.text(), "5/5", "the lives left")
        self.assertEqual(self.view.note(), "", "no banner over the field")
        self.assertIn("right-click to seal", self.page.controls.text())

    def test_a_click_opens_and_a_right_click_seals(self) -> None:
        self.click((4, 4))
        shut = [c for c in self.game().cells() if c not in self.game().dissipated]
        traps = self.game().traps
        safe, trap = next(c for c in shut if c not in traps), next(c for c in shut if c in traps)
        self.click(trap, right=True)
        self.assertEqual(self.game().seals, {trap})
        self.click(safe)
        self.assertIn(safe, self.game().dissipated)

    def test_the_controls_picked_change_a_lock_already_open(self) -> None:
        self.click((4, 4))
        game = self.game()
        self.choose(LocksControls.HOLD)
        self.assertIs(self.game(), game, "the lock carries on")
        self.assertIn("click to seal", self.page.controls.text())
        self.assertNotIn("right-click", self.page.controls.text())
        shut = next(c for c in game.cells() if c not in game.dissipated)
        self.click(shut)
        self.assertEqual(game.seals, {shut})
        self.window.close_game()
        self.window.open_game(Cabinet.MINES)
        self.assertTrue(present(self.view.spec).tap_flags, "kept")

    def test_a_tutorial_starts_again_to_teach_the_controls_picked(self) -> None:
        self.pick_size("tutorial")
        self.choose(LocksControls.HOLD)
        lesson = self.game()
        assert isinstance(lesson, GuidedLock)
        self.assertIs(lesson.controls, Controls.HOLD_CLICK)

    def test_picking_controls_leaves_another_game_alone(self) -> None:
        self.window.open_game(Cabinet.SNAKE)
        game, said = self.view.game, self.page.controls.text()
        self.choose(LocksControls.HOLD)
        self.assertIs(self.view.game, game)
        self.assertEqual(self.page.controls.text(), said)

    def test_the_compendium_is_only_magical_locks(self) -> None:
        button = self.page.compendium.button
        for mode in ("vault", "hourglass", "classic"):
            self.pick_mode(mode)
            self.assertFalse(button.isHidden(), mode)
        self.click((4, 4))
        dialog = self.page.compendium.make()
        self.addCleanup(dialog.deleteLater)
        self.assertTrue(self.view.paused, "reading it stops the clock")
        self.window.open_game(Cabinet.SNAKE)
        self.assertTrue(button.isHidden())

    def test_holding_to_open_the_first_click_opens_then_a_click_seals(self) -> None:
        self.choose(LocksControls.HOLD)
        self.click((4, 4), right=True)  # the first click opens, whichever button
        self.assertEqual(self.game().seals, set())
        self.assertIs(self.game().phase, Phase.PLAYING)
        self.assertIn((4, 4), self.game().dissipated)
        self.assertNotIn((4, 4), self.game().traps)
        charged = next(c for c in self.game().cells() if c not in self.game().dissipated)
        self.click(charged)
        self.assertEqual(self.game().seals, {charged}, "a click seals, as the phone's tap")
        self.click(charged, right=True)
        self.assertEqual(self.game().seals, set(), "either button takes it off")
        self.click(charged, right=True)
        self.assertEqual(self.game().seals, {charged})
        self.view.tick(0.1)
        self.assertEqual(self.page.bar.score.text(), "9")
        self.assertFalse(self.view.grab().isNull())

    def test_in_standard_a_trap_costs_a_life_and_resets_the_lock(self) -> None:
        self.click((4, 4))
        self.click(min(self.game().traps))
        self.view.tick(0.02)
        self.assertFalse(self.game().over)
        self.assertEqual(self.page.bar.status.text(), "4/5")
        self.assertEqual(self.game().dissipated, set(), "a padlock is one sector: all of it")
        self.assertEqual(self.book.arcade.scores().plays(Cabinet.MINES), 10, "still playing")

    def test_in_hardcore_a_trap_ends_it_and_shows_the_lock(self) -> None:
        self.choose(LocksControls.HOLD)
        self.hardcore()
        self.assertEqual(self.view.variant, "beginner")
        self.click((4, 4))
        trap = min(self.game().traps)
        self.hold(trap)  # a held click dissipates, and this one springs a trap
        self.view.tick(0.02)
        self.assertTrue(self.game().over)
        self.assertEqual(self.status(), "Game over. Better luck next time.")
        self.assertEqual(self.page.bar.best.text(), "–", "a loss sets no time")
        self.assertEqual(self.view.note(), "", "no banner hides the field")
        self.assertFalse(self.view.grab().isNull(), "the traps and wrong seals draw")
        self.assertEqual(self.book.arcade.scores().plays(Cabinet.MINES), 11, "10 trinkets, this")
        sprung = self.game()
        QTest.mouseDClick(self.view, Qt.MouseButton.LeftButton, pos=self.view.rect().center())
        self.assertIsNot(self.game(), sprung, "a double click plays again")
        self.assertFalse(self.game().over)
        self.assertEqual(self.game().size, sprung.size)

    def test_opening_the_lock_sets_a_best_time(self) -> None:
        self.click((4, 4))
        self.view.tick(0.25)
        self.view.tick(0.25)
        game = self.game()
        for cell in game.cells():
            if cell not in game.traps and cell not in game.dissipated:
                game.dissipate(cell)
        self.view.tick(0.01)
        self.assertTrue(game.won)
        self.assertIn("a new best time", self.status())
        self.assertEqual(self.page.bar.best.text(), "0:00")
        fastest = self.book.arcade.fastest(Cabinet.MINES, "beginner.standard")
        self.assertAlmostEqual(fastest or 0, 0.5, msg="Standard's own")
        self.assertIsNone(self.book.arcade.fastest(Cabinet.MINES, "beginner"))
        self.assertEqual(self.page.bar.score.text(), "0", "every trap sealed")
        records = self.page.standings
        assert records is not None
        self.assertTrue(records.isVisible(), "a win pops up the records")
        self.assertEqual(records.heading.text(), "Won! New record!")

    def test_every_size_is_open_and_the_one_picked_is_remembered(self) -> None:
        self.pick_size("expert")
        self.assertIs(self.game().size, Size.DOOR, "never won, and open")
        self.assertEqual(self.page.bar.score.text(), "85")
        self.pick_difficulty("zen")
        self.assertEqual((self.game().size, self.view.variant), (Size.DOOR, "expert.zen"))
        self.assertEqual(self.page.bar.status.text(), "∞")
        self.page.bar.again.click()
        self.assertEqual(self.game().size, Size.DOOR, "New game keeps the size")
        self.window.close_game()
        self.window.open_game(Cabinet.MINES)
        self.assertEqual(self.view.variant, "expert.zen", "remembered, with its mode")
        self.assertEqual(self.book.setting("arcade.mines.variant", ""), "expert.zen")

    def test_the_vault_is_kept_on_this_computer_with_its_charms_and_abandon(self) -> None:
        from unittest import mock

        from magicallocks.finds import CHARMS
        from magicallocks.vault import START, ZONE, Vault
        from PySide6.QtWidgets import QMessageBox

        self.pick_mode("vault")
        vault = self.view.game
        assert isinstance(vault, Vault)
        self.assertFalse(self.page.vault.charms.isHidden(), "Charms, while a vault is played")
        self.assertFalse(self.page.vault.abandon.isHidden())
        middle = (START[0] * ZONE + 30, START[1] * ZONE + 30)
        vault.point(middle[0] + 0.5, middle[1] + 0.5, alt=False)
        vault.kept()
        opened = set(vault.dissipated)
        self.assertTrue(opened)
        self.window.close_game()  # (leaving writes the vault waiting)
        self.assertIsNotNone(self.book.vaults.form("standard"), "in the profile")
        self.window.open_game(Cabinet.MINES)
        again = self.view.game
        assert isinstance(again, Vault)
        self.assertIsNot(again, vault)
        self.assertEqual(again.dissipated, opened, "where it was left")
        again.hoard.charms[CHARMS[1]] = 1
        self.page.show_play()
        self.assertFalse(self.page.tools.isHidden(), "the charms, under the lock")
        self.assertEqual(list(self.page.tools.buttons), [kind.value for kind in CHARMS])
        self.page.tools.buttons["scry"].click()
        self.assertTrue(again.hoard.scrying, "one press holds up a scrying stone")
        yes = QMessageBox.StandardButton.Yes
        with mock.patch.object(QMessageBox, "question", return_value=yes):
            self.assertTrue(self.page.vault.abandon_vault())
        self.assertIsNone(self.book.vaults.form("standard"), "abandoned: let go")
        self.pick_mode("classic")
        self.assertTrue(self.page.tools.isHidden(), "nor their buttons")
        self.assertTrue(self.page.vault.charms.isHidden(), "not a vault: no Charms")

    def test_a_run_pays_shards_as_its_left_and_they_fill_a_crystal(self) -> None:
        from magicallocks.hourglass import MIDDLE, Run

        self.pick_mode("hourglass")
        run = self.game()
        assert isinstance(run, Run)
        button = self.page.unlocks.button
        self.assertEqual((button.isHidden(), button.text()), (False, "Shards · 0"))
        left, top, _side, _side = run.sectors.box(MIDDLE)
        run.point(left + 5.5, top + 5.5)
        for cell in run.sectors.cells(MIDDLE):
            if cell not in run.traps:
                run.dissipate(cell)
        self.window.close_game()  # (left in the middle: it still pays)
        self.assertEqual(self.book.glass.glass().shards, 1)
        self.book.glass.earn(4)
        self.window.open_game(Cabinet.MINES)
        dialog = self.page.unlocks.make()
        dialog.fill.click()
        self.page.unlocks.closed(dialog)
        self.assertEqual(self.book.glass.glass().times("longer"), 1)
        again = self.game()
        assert isinstance(again, Run)
        self.assertEqual(again.seconds_left, 70)
        self.pick_mode("classic")
        self.assertTrue(button.isHidden())

    def test_a_pause_hides_the_field(self) -> None:
        self.click((4, 4))
        playing = self.view.grab().toImage()
        self.view.set_paused(True)
        self.assertNotEqual(self.view.grab().toImage(), playing, "the numbers are hidden")
        self.view.set_paused(False)
        self.assertEqual(self.view.grab().toImage(), playing)

    def tip_at(self, cell: tuple[int, int]) -> str:
        """Rest the pointer on ``cell``; return the tooltip shown."""
        at = self.at(cell)
        event = QHelpEvent(QEvent.Type.ToolTip, at, self.view.mapToGlobal(at))
        self.app.sendEvent(self.view, event)
        return QToolTip.text() if QToolTip.isVisible() else ""

    def test_each_mode_has_its_tutorial_first(self) -> None:
        self.pick_size("tutorial")
        self.assertIsInstance(self.game(), GuidedLock)
        self.pick_mode("vault")
        self.pick_size("vault-tutorial")
        self.assertIsInstance(self.game(), PracticeVault)

    def test_a_tutorials_stones_have_tooltips(self) -> None:
        self.pick_size("tutorial")
        self.click((4, 4))
        shut = next(c for c in sorted(self.game().cells()) if c not in self.game().dissipated)
        self.assertEqual(self.tip_at(shut), Controls.CLICK.put(UNOPENED))

    def test_the_figures_tooltips_are_only_magical_locks(self) -> None:
        bar = self.page.bar
        self.assertEqual((bar.score.toolTip(), bar.status.toolTip()), (TRAPS_TIP, LIVES_TIP))
        self.window.open_game(Cabinet.SNAKE)
        for figure in (bar.score, bar.score_caption, bar.status, bar.status_caption):
            self.assertEqual(figure.toolTip(), "")
        self.assertEqual(self.tip_at((1, 1)), "", "nor has its play any")
        self.window.open_game(Cabinet.MINES)
        self.assertEqual(bar.score_caption.toolTip(), TRAPS_TIP)

    def test_the_map_is_a_screen_of_its_own(self) -> None:
        self.pick_size("archive")
        self.assertTrue(self.page.bar.map.isVisible())
        self.page.bar.map.click()
        play = present(self.view.play)
        self.assertTrue(play.mapping)
        self.assertFalse(self.view.grab().isNull(), "the whole lock draws")
        QTest.keyClick(self.view, Qt.Key.Key_Escape)
        self.assertFalse(play.mapping, "Esc goes back to play")
        self.assertTrue(self.window.isVisible())

    def test_the_card_counts_wins(self) -> None:
        self.hardcore()
        self.click((4, 4))
        self.click(min(self.game().traps))
        self.view.tick(0.02)
        self.window.close_game()
        cards = present(self.window.panels).side_quests.cards
        card = next(card for card in cards if card.cabinet is Cabinet.MINES)
        self.assertEqual(card.note.text(), "10 won  ·  11 played", "and the trinkets before")


if __name__ == "__main__":
    unittest.main()
