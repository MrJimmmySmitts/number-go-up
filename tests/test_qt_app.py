"""Tests for the Qt main window so far (header, character strip), run offscreen."""

from __future__ import annotations

import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import shiboken6
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QCheckBox, QLabel, QLineEdit, QPushButton
    from qt_fakes import qt_app
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from checks import add_default_tasks, present
from remember_fakes import MemoryKeys
from sealbox.keys import ScryptCost

from numbergoup.domain.errors import UserError
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.profiles import ProfileStore
from numbergoup.remember import RememberMe
from numbergoup.service.book import Book

CHEAP = ScryptCost(n=2**10)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class QtMainWindowTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def setUp(self) -> None:
        from numbergoup.ui_qt.app import MainWindow

        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)  # last: after every window has closed
        self.store = ProfileStore(Path(self._dir.name), cost=CHEAP)
        database, _ = self.store.create("Jim", "correct horse")
        self.profile_id = self.store.profiles()[0].id
        self.book = Book(database)
        add_default_tasks(self.book)
        self.window = MainWindow(self.book)
        # Wide enough for the title bar's full words (offscreen text is drawn wide):
        # test_qt_square covers how it fits a narrow window.
        self.window.resize(3200, 1100)
        self.window.show()
        self.app.processEvents()

    def tearDown(self) -> None:
        if self.window.isVisible():
            self.window.close()

    def labels(self) -> list[str]:
        return [w.text() for w in self.window.findChildren(QLabel) if w.isVisible()]

    def button(self, prefix: str) -> QPushButton:
        return next(
            b
            for b in self.window.findChildren(QPushButton)
            if b.isVisible() and b.text().strip().endswith(prefix)
        )

    def test_logging_a_task_updates_the_strip_and_summary(self) -> None:
        self.assertTrue(any(t.endswith("Nothing done yet today") for t in self.labels()))
        self.assertIn("The Town Square", self.labels())
        task = self.book.tasks.add("Run a marathon", Rarity.LEGENDARY, [Skill.STRENGTH])
        self.book.tasks.log(task.id)
        self.app.processEvents()
        labels = self.labels()
        self.assertTrue(any("1 done today" in t for t in labels), labels)
        self.assertTrue(any("XP earned" in t and t.startswith("Level 2") for t in labels), labels)
        self.assertIn("▲ 1-day streak", labels)

    def settings(self) -> Any:
        return present(self.window.title_bar).settings

    def test_about_shows_the_version_and_the_window_has_the_icon(self) -> None:
        from numbergoup.domain.about import VERSION

        with mock.patch("numbergoup.ui_qt.square.settings_menu.QMessageBox.about") as about:
            self.settings().about_action.trigger()
        self.assertIn(VERSION, about.call_args.args[2])
        self.assertIn("All rights reserved", about.call_args.args[2])
        from numbergoup.ui_qt.app_icon import app_icon, use_app_icon

        self.assertFalse(app_icon().isNull())
        # Patched: the real calls change the whole test process (every later window).
        with (
            mock.patch("numbergoup.ui_qt.app_icon.QApplication.setWindowIcon") as set_icon,
            mock.patch("numbergoup.ui_qt.app_icon.ctypes") as windows,
            mock.patch("numbergoup.ui_qt.app_icon.sys.platform", "win32"),
        ):
            use_app_icon()
        self.assertFalse(set_icon.call_args.args[0].isNull())
        windows.windll.shell32.SetCurrentProcessExplicitAppUserModelID.assert_called_once_with(
            "AlloWorld.NumberGoUp"
        )

    def test_volume_slider_and_sound_toggle(self) -> None:
        settings = self.settings()
        settings.volume.setValue(52)
        self.assertEqual(self.book.setting("sound.volume", None), 50, "snapped to steps of 5")
        self.assertIn("Sound on", settings.sound_action.text())
        settings.sound_action.trigger()
        self.assertFalse(self.book.setting("sound", None))
        self.assertIn("Sound off", settings.sound_action.text())
        settings.volume.setValue(0)
        settings.sound_action.trigger()
        self.assertTrue(self.book.setting("sound", None))
        self.assertEqual(self.book.setting("sound.volume", None), 50, "unmuting at 0 picks 50%")

    def test_counting_can_be_turned_off_and_on_in_settings(self) -> None:
        settings = self.settings()
        self.assertTrue(settings.counting_action.isChecked(), "on until turned off")
        settings.counting_action.trigger()
        self.assertFalse(self.book.usage.counting)
        self.assertIsNone(self.book.usage.count("clicks"))
        self.assertNotIn("clicks", self.book.usage.totals())
        settings.counting_action.trigger()
        self.assertTrue(self.book.usage.counting)

    def test_the_title_bar_has_the_main_buttons(self) -> None:
        for text in ("Records", "Unlock Mode", "Settings  ▾", "Mini view"):
            self.assertIsNotNone(self.button(text), text)
        self.assertIn("The Town Square", self.window.windowTitle())

    def test_call_reports_problems_in_the_status_line(self) -> None:
        def fails() -> None:
            raise UserError("That can't be done.")

        self.assertIsNone(self.window.call(fails))
        self.assertIn("That can't be done.", self.labels())
        self.assertTrue(self.window.call(lambda: None))

    def test_a_hint_after_the_status_line_is_gone_is_dropped(self) -> None:
        # A task card can outlive the window's page (CI saw one hovered after its
        # window was deleted): what it says then goes nowhere, and nothing fails.
        status = self.window.findChild(QLabel, "status")
        assert status is not None
        shiboken6.delete(status)
        self.window.say("Mulch the garden beds  ·  press and hold to complete")

    def test_call_reports_disk_trouble_too(self) -> None:
        def fails() -> None:
            raise OSError("disk full")

        with mock.patch.object(self.window.sounds, "play") as play:
            self.assertIsNone(self.window.call(fails))
        play.assert_called_once_with("refused")
        self.assertIn("Couldn't save that: disk full", self.labels())

    def test_a_failed_completion_puts_the_card_back(self) -> None:
        card = present(self.window.panels).board.cards()[0]
        with (
            mock.patch.object(self.book.tasks, "log", side_effect=UserError("Locked.")),
            mock.patch.object(self.window, "refresh") as refresh,
            mock.patch("numbergoup.ui_qt.main_window.status.QApplication.beep"),
        ):
            self.window._complete(card)
        refresh.assert_called_once_with()
        self.assertIn("Locked.", self.labels())

    def test_midnight_rolls_the_journal_over(self) -> None:
        from datetime import timedelta

        today = self.book.today()
        tomorrow = today + timedelta(days=1)
        self.window.day_watch.check()  # the same day: nothing happens
        self.assertEqual(present(self.window.panels).journal.day, today)
        with (
            mock.patch.object(self.book, "today", return_value=tomorrow),
            mock.patch.object(self.book, "back_up", side_effect=OSError("disk full")),
        ):
            self.window.day_watch.check()
            self.assertEqual(present(self.window.panels).journal.day, tomorrow)

    def test_sync_messages_from_phones(self) -> None:
        from numbergoup.sync.session import SyncResult

        self.window.phones.on_synced(SyncResult("x", "", 0, 0, 0))
        self.assertIn("Synced with your phone: nothing new.", self.labels())
        self.window.phones.on_synced(SyncResult("x", "Pixel", 1, 4, 2))
        self.assertIn("Synced with Pixel: 4 in, 1 out. 2 couldn't be used.", self.labels())
        self.window.phones.on_sync_failed("wrong key")
        self.assertIn("A phone couldn't sync: wrong key", self.labels())

    def test_a_phone_link_that_cant_listen_is_reported(self) -> None:
        from numbergoup.ui_qt.app import MainWindow

        self.window.close()
        link = mock.Mock()
        link.devices.return_value = ["a phone"]
        link.start.side_effect = OSError("port in use")
        book = Book(self.store.unlock(self.profile_id, "correct horse"))
        window = MainWindow(book, link=lambda _window: link)
        self.addCleanup(window.close)
        self.assertIs(window.phone_link, link)
        self.assertIn("couldn't listen", present(window._status).text())

    def test_without_a_phone_link(self) -> None:
        from numbergoup.ui_qt.app import MainWindow

        self.window.close()
        book = Book(self.store.unlock(self.profile_id, "correct horse"))
        window = MainWindow(book, link=None)
        self.addCleanup(window.close)
        with self.assertRaisesRegex(UserError, "can't be linked"):
            _ = window.phone_link
        window.open_link()  # nothing to open
        self.assertIsNone(window.link_window)

    def test_ctrl_s_saves_the_note_and_a_notice_is_shown(self) -> None:
        from numbergoup.ui_qt.app import MainWindow

        QTest.keyClicks(present(self.window.panels).notes._title, "Shopping")
        self.window._save_note()
        self.assertEqual([n.title for n in self.book.notes.all()], ["Shopping"])
        self.window.close()
        database = self.store.unlock(self.profile_id, "correct horse")
        database.notice = "Your earlier data was imported."
        window = MainWindow(Book(database))
        self.addCleanup(window.close)
        self.assertEqual(present(window._status).text(), "Your earlier data was imported.")

    def test_a_restored_window_stays_as_it_is_and_is_remembered(self) -> None:
        from numbergoup.domain.window_place import Place

        self.window.show_placed()
        QTest.qWait(20)
        self.assertTrue(self.window.isMaximized(), "maximised the first time")
        self.window.showNormal()  # as Windows' Snap leaves a window: not maximised
        width = self.window.minimumWidth()
        self.window.resize(width, 480)
        QTest.qWait(20)
        self.assertFalse(self.window.isMaximized(), "it isn't forced back to maximised")
        self.window.save_place()
        place = Place.from_text(self.book.setting("window.place", ""))
        assert place is not None
        self.assertEqual((place.width, place.height, place.maximised), (width, 480, False))
        self.window.hide()
        self.window.show_placed()
        QTest.qWait(20)
        self.assertEqual((self.window.width(), self.window.height()), (width, 480))
        self.assertFalse(self.window.isMaximized())

    def test_renaming_the_character(self) -> None:
        with mock.patch(
            "numbergoup.ui_qt.character.QInputDialog.getText",
            return_value=("  Allo   Bear ", True),
        ):
            present(self.window.panels).strip.rename()
        self.assertEqual(self.book.setting("character.name", None), "Allo Bear")
        self.assertIn("Allo Bear", self.labels())

    def test_closing_releases_the_profile(self) -> None:
        self.window.close()
        database = self.store.unlock(self.profile_id, "correct horse")  # not locked any more
        Book(database).close()


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class QtSessionTests(unittest.TestCase):
    def test_login_then_main_window(self) -> None:
        from numbergoup.ui_qt.main import QtSession

        app = qt_app()
        with tempfile.TemporaryDirectory() as folder:
            session = QtSession(ProfileStore(Path(folder), cost=CHEAP), legacy=[])
            login = session.login
            for field, text in zip(
                [w for w in login.findChildren(QLineEdit) if w.isVisible()],
                ("Jim", "correct horse", "correct horse"),
                strict=True,
            ):
                field.setText(text)
            create = next(
                b for b in login.findChildren(QPushButton) if b.text() == "Create profile"
            )
            create.click()
            for _ in range(300):  # creating a profile runs on a short timer
                app.processEvents()
                time.sleep(0.01)
                if not login.busy and any(b.isVisible() for b in login.findChildren(QCheckBox)):
                    break
            next(b for b in login.findChildren(QCheckBox) if b.isVisible()).setChecked(True)
            next(
                b
                for b in login.findChildren(QPushButton)
                if b.isVisible() and b.text() == "Continue"
            ).click()
            app.processEvents()
            self.assertIsNotNone(session.window)
            self.assertTrue(present(session.window).isVisible())
            self.assertFalse(login.isVisible())
            present(session.window).close()

    def test_a_remembered_profile_opens_straight_in_until_it_is_locked(self) -> None:
        from numbergoup.ui_qt.main import QtSession

        app = qt_app()
        with tempfile.TemporaryDirectory() as folder:
            store = ProfileStore(Path(folder), cost=CHEAP)
            database, _code = store.create("Jim", "correct horse")
            profile_id = present(database.profile_id)
            database.close()
            keys = MemoryKeys()
            RememberMe(store, keys).unlock(profile_id, "correct horse", remember=True).close()
            session = QtSession(store, legacy=[], remember=RememberMe(store, keys))
            window = present(session.window)
            self.assertTrue(window.isVisible())
            self.assertFalse(session.login.isVisible(), "no password asked")
            assert window.title_bar is not None
            window.title_bar.settings.lock_action.trigger()
            app.processEvents()
            self.assertIsNone(session.window)
            self.assertFalse(window.isVisible())
            self.assertTrue(session.login.isVisible())
            self.assertIn("Remember me is off", session.login.message())
            self.assertEqual(keys.kept, {})
            store.unlock(profile_id, "correct horse").close()  # the window let it go
            session.login.close()

    def test_a_bad_remembered_key_falls_back_to_the_password(self) -> None:
        from numbergoup.ui_qt.main import QtSession

        qt_app()
        with tempfile.TemporaryDirectory() as folder:
            store = ProfileStore(Path(folder), cost=CHEAP)
            database, _code = store.create("Jim", "correct horse")
            profile_id = present(database.profile_id)
            database.close()
            keys = MemoryKeys()
            RememberMe(store, keys).unlock(profile_id, "correct horse", remember=True).close()
            keys.kept[profile_id] = b"\x00" * 32  # damaged, or someone else's
            session = QtSession(store, legacy=[], remember=RememberMe(store, keys))
            self.assertIsNone(session.window)
            self.assertTrue(session.login.isVisible())
            self.assertIn("Remember me was turned off", session.login.message())
            self.assertIn("Jim", [w.text() for w in session.login.findChildren(QLabel)])
            self.assertEqual(keys.kept, {})
            session.login.close()


if __name__ == "__main__":
    unittest.main()
