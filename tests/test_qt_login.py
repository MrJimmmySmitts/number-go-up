"""Tests for the login window, run offscreen. Skipped without PySide6."""

from __future__ import annotations

import os
import sys
import tempfile
import time
import unittest
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtWidgets import QApplication, QCheckBox, QLabel, QLineEdit, QPushButton
    from qt_fakes import qt_app
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from checks import present
from remember_fakes import MemoryKeys
from sealbox.keys import ScryptCost

from numbergoup.domain.constants import DATABASE_NAME
from numbergoup.profiles import IMPORTED_NOTICE, ProfileStore
from numbergoup.remember import RememberMe
from numbergoup.service.book import Book
from numbergoup.storage.database import Database
from numbergoup.storage.old_data import find_old_data

if TYPE_CHECKING:
    from numbergoup.ui_qt.windows.login import LoginWindow

CHEAP = ScryptCost(n=2**10)
DAY = date(2026, 12, 10)  # the old data's journal day: fixed, so a run over midnight passes


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class QtLoginTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def setUp(self) -> None:
        from numbergoup.ui_qt.windows.login import LoginWindow

        self._dir = tempfile.TemporaryDirectory()
        self.folder = Path(self._dir.name)
        self.store = ProfileStore(self.folder, cost=CHEAP)
        self.opened: list[Database] = []
        self.answers: list[bool] = []
        self.make = lambda **kw: LoginWindow(
            self.store, confirm=lambda _q: self.answers.pop(0), **kw
        )
        self._window: LoginWindow | None = None

    def tearDown(self) -> None:
        if self._window is not None:
            self._window.close()
        for database in self.opened:
            database.close()
        self._dir.cleanup()

    # ----- helpers -----

    @property
    def window(self) -> LoginWindow:
        return present(self._window)

    def start(self, **kw: object) -> None:
        self._window = self.make(**kw)
        self.window.opened.connect(self.opened.append)
        self.window.show()
        self.settle()

    def settle(self) -> None:
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            self.app.processEvents()
            if not self.window.busy:
                time.sleep(0.03)
                self.app.processEvents()
                return
            time.sleep(0.01)

    def fields(self) -> list[QLineEdit]:
        return [w for w in self.window.findChildren(QLineEdit) if w.isVisible()]

    def press(self, text: str) -> None:
        buttons = [b for b in self.window.findChildren(QPushButton) if b.isVisible()]
        button = next((b for b in buttons if b.text() == text), None)
        self.assertIsNotNone(button, f"no {text!r} button among {[b.text() for b in buttons]}")
        present(button).click()
        self.settle()

    def fill(self, *values: str) -> None:
        for field, value in zip(self.fields(), values, strict=True):
            field.setText(value)

    def visible_texts(self) -> list[str]:
        return [w.text() for w in self.window.findChildren(QLabel) if w.isVisible()]

    def make_profile(self, name: str = "Jim", password: str = "correct horse") -> tuple[str, str]:
        database, code = self.store.create(name, password)
        database.close()
        return next(p.id for p in self.store.profiles() if p.name == name), code

    # ----- tests -----

    def test_first_run_imports_old_data_after_the_recovery_key_is_saved(self) -> None:
        old = Book(Database(self.folder / DATABASE_NAME))
        old.journal.add(DAY, "from before")
        old.close()
        self.start(import_from=find_old_data(self.folder, legacy=[]))
        self.assertIn("Create your profile", self.visible_texts())
        self.fill("Jim", "correct horse", "correct horsf")
        self.press("Create profile")
        self.assertIn("don't match", self.window.message())
        self.fill("Jim", "correct horse", "correct horse")
        self.press("Create profile")
        key = next(t for t in self.visible_texts() if t.count("-") == 7)
        self.press("Continue")
        self.assertIn("Tick the box", self.window.message())
        self.assertEqual(self.opened, [])
        next(b for b in self.window.findChildren(QCheckBox) if b.isVisible()).setChecked(True)
        self.press("Continue")
        self.assertEqual(len(self.opened), 1)
        database = self.opened[0]
        self.assertEqual(database.notice, IMPORTED_NOTICE)
        book = Book(database)
        self.assertEqual([e.text for e in book.journal.entries_on(DAY)], ["from before"])
        self.assertFalse(book.routine.due, "imported data has its tasks: no routine survey")
        self.assertFalse((self.folder / DATABASE_NAME).exists())
        self.assertEqual(len(key.replace("-", "").replace("\n", "")), 32)

    def daybook(self) -> Path:
        path = self.folder / "Daybook" / "daybook.db"
        path.parent.mkdir()
        old = Book(Database(path))
        old.journal.add(DAY, "from Daybook")
        old.close()
        return path

    def create_first(self, *, bring: bool) -> None:
        self.assertIn("Create your profile", self.visible_texts())
        box = next(b for b in self.window.findChildren(QCheckBox) if b.isVisible())
        self.assertEqual(box.text(), "Bring in my tasks, journal and notes from Daybook")
        self.assertTrue(box.isChecked(), "offered, ticked to start with")
        box.setChecked(bring)
        self.fill("Jim", "correct horse", "correct horse")
        self.press("Create profile")
        next(b for b in self.window.findChildren(QCheckBox) if b.isVisible()).setChecked(True)

    def test_daybook_comes_in_when_asked_then_its_files_can_go(self) -> None:
        daybook = self.daybook()
        self.start(import_from=find_old_data(self.folder, legacy=[daybook]))
        self.create_first(bring=True)
        self.answers.append(True)  # delete Daybook's copy
        self.press("Continue")
        self.assertEqual(self.answers, [], "the question was asked")
        book = Book(self.opened[0])
        self.assertEqual([e.text for e in book.journal.entries_on(DAY)], ["from Daybook"])
        self.assertFalse(daybook.parent.exists(), "Daybook's unencrypted copy is gone")

    def test_daybook_stays_out_when_unticked(self) -> None:
        daybook = self.daybook()
        self.start(import_from=find_old_data(self.folder, legacy=[daybook]))
        self.create_first(bring=False)
        self.press("Continue")  # no question about Daybook's files: answers is empty
        book = Book(self.opened[0])
        self.assertEqual(book.journal.entries_on(DAY), [])
        self.assertTrue(book.routine.due, "a fresh profile starts with the routine survey")
        self.assertTrue(daybook.exists())
        self.assertIsNotNone(find_old_data(self.folder, legacy=[daybook]), "offered again")

    def test_unlock_reports_a_wrong_password_then_opens(self) -> None:
        self.make_profile()
        self.start()
        self.assertIn("Who's using it?", self.visible_texts())
        self.press("Jim")
        self.fill("wrong password")
        self.press("Unlock")
        self.assertIn("isn't right", self.window.message())
        self.assertEqual(self.opened, [])
        self.fill("correct horse")
        self.fields()[0].returnPressed.emit()  # Enter works as well as the button
        self.settle()
        self.assertEqual(len(self.opened), 1)

    def remember_box(self) -> QCheckBox | None:
        boxes = [b for b in self.window.findChildren(QCheckBox) if b.isVisible()]
        return next((b for b in boxes if b.text().startswith("Remember me")), None)

    def test_remember_me_is_ticked_to_keep_the_key(self) -> None:
        profile_id, _code = self.make_profile()
        keys = MemoryKeys()
        remember = RememberMe(self.store, keys)
        self.start(remember=remember)
        self.press("Jim")
        box = present(self.remember_box())
        self.assertFalse(box.isChecked(), "off unless asked for")
        self.assertIn("never your password", box.toolTip())
        box.setChecked(True)
        self.fill("correct horse")
        self.press("Unlock")
        self.assertEqual(len(self.opened), 1)
        self.assertTrue(remember.is_remembered(profile_id))
        self.assertEqual(set(keys.kept), {profile_id})
        self.opened.pop().close()
        self.window.show_unlock(self.store.profile(profile_id))
        box = present(self.remember_box())
        self.assertTrue(box.isChecked(), "shows that it's remembered")
        box.setChecked(False)
        self.fill("correct horse")
        self.press("Unlock")
        self.assertFalse(remember.is_remembered(profile_id))
        self.assertEqual(keys.kept, {})

    def test_remember_me_is_hidden_where_nothing_can_keep_a_key(self) -> None:
        self.make_profile()
        self.start()  # no secret store
        self.press("Jim")
        self.assertIsNone(self.remember_box())
        self.fill("correct horse")
        self.press("Unlock")
        self.assertEqual(len(self.opened), 1)

    def test_deleting_a_profile_forgets_it(self) -> None:
        profile_id, _code = self.make_profile()
        remember = RememberMe(self.store, MemoryKeys())
        remember.unlock(profile_id, "correct horse", remember=True).close()
        self.start(remember=remember)
        self.window.show_delete(self.store.profile(profile_id))
        self.fill("correct horse")
        self.answers.append(True)
        self.press("Delete forever")
        self.assertIsNone(remember.profile())

    def test_forgotten_password_is_reset_with_the_recovery_key(self) -> None:
        profile_id, code = self.make_profile()
        self.start()
        self.press("Jim")
        self.press("Forgot password?")
        self.fill(code.lower().replace("-", " "), "battery staple", "battery staple")
        self.press("Reset password and unlock")
        self.assertEqual(len(self.opened), 1)
        self.opened.pop().close()
        self.store.unlock(profile_id, "battery staple").close()

    def test_change_password(self) -> None:
        profile_id, _ = self.make_profile()
        self.start()
        self.press("Jim")
        self.press("Change password")
        self.fill("correct horse", "new password 1", "new password 1")
        self.press("Change password")
        self.assertIn("Password changed", self.window.message())
        self.store.unlock(profile_id, "new password 1").close()

    def test_delete_asks_first_and_needs_the_password(self) -> None:
        self.make_profile("Jim")
        self.make_profile("Sam")
        self.start()
        self.press("Jim")
        self.press("Delete")
        self.fill("correct horse")
        self.answers.append(False)
        self.press("Delete forever")
        self.assertEqual(len(self.store.profiles()), 2, "saying no keeps the profile")
        self.answers.append(True)
        self.press("Delete forever")
        self.assertEqual([p.name for p in self.store.profiles()], ["Sam"])
        self.assertIn("Jim was deleted.", self.window.message())

    def test_show_toggles_a_password_field(self) -> None:
        self.start()
        password = self.fields()[1]
        self.assertEqual(password.echoMode(), QLineEdit.EchoMode.Password)
        show = next(
            b
            for b in self.window.findChildren(QPushButton)
            if b.isVisible() and b.text() == "Show"
        )
        show.click()
        self.assertEqual(password.echoMode(), QLineEdit.EchoMode.Normal)
        self.assertEqual(show.text(), "Hide")

    def test_copied_recovery_key_is_cleared_from_the_clipboard(self) -> None:
        from numbergoup.ui_qt.windows.login import clear_if_unchanged

        clipboard = QGuiApplication.clipboard()
        clipboard.setText("ABCD-EFGH")
        clear_if_unchanged("something else")
        self.assertEqual(clipboard.text(), "ABCD-EFGH", "only the copied key is cleared")
        clear_if_unchanged("ABCD-EFGH")
        self.assertEqual(clipboard.text(), "")

    def test_a_new_profile_starts_with_the_routine_survey(self) -> None:
        self.start()
        self.fill("Jim", "correct horse", "correct horse")
        self.press("Create profile")
        next(b for b in self.window.findChildren(QCheckBox) if b.isVisible()).setChecked(True)
        self.press("Continue")
        self.assertEqual(len(self.opened), 1)
        book = Book(self.opened[0])
        self.assertTrue(book.routine.due)
        self.assertEqual(book.tasks.states(), [], "no tasks until they're picked")

    def test_closing_on_the_recovery_page_closes_the_new_profile(self) -> None:
        self.start()
        self.fill("Jim", "correct horse", "correct horse")
        self.press("Create profile")
        self.window.close()
        self._window = None
        profile_id = self.store.profiles()[0].id
        self.store.unlock(profile_id, "correct horse").close()  # not left locked


if __name__ == "__main__":
    unittest.main()
