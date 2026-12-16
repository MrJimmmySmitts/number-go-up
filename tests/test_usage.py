"""Tests for counting what's done in the app: clicks, keys, opens, minutes and pages."""

from __future__ import annotations

import asyncio
import os
import sqlite3
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from typing import Any
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.domain.constants import DATABASE_NAME
from numbergoup.domain.usage import (
    CLICKS,
    KEYS,
    MINUTES,
    MOST,
    OPENS,
    VISITS,
    added,
    counts_text,
    read_counts,
)
from numbergoup.pocket.records import number_sections
from numbergoup.service.book import Book
from numbergoup.storage.database import Database
from numbergoup.storage.schema import SCHEMA_VERSION
from numbergoup.sync.changes import Change
from numbergoup.wording import numbers as words

THURSDAY = date(2026, 12, 17)
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "schema_v18.sql"


class CountsTests(unittest.TestCase):
    def test_a_row_s_counts_are_checked(self) -> None:
        self.assertEqual(read_counts('{"clicks": 3, "keys": 0}'), {"clicks": 3, "keys": 0})
        hostile = (
            '{"clicks": -1, "keys": true, "opens": 1.5, "visits": "9", "minutes": 1e30,'
            ' "secret": 4, "\'; DROP TABLE usage; --": 1}'
        )
        self.assertEqual(read_counts(hostile), {}, "only known counters, whole and in range")
        self.assertEqual(read_counts(f'{{"clicks": {MOST + 1}}}'), {})
        for damaged in ("", "[1, 2]", "{", "null", None, 7):
            self.assertEqual(read_counts(damaged), {}, damaged)

    def test_counts_add_up_and_are_kept_in_order(self) -> None:
        self.assertEqual(added({CLICKS: 2}, {CLICKS: 3, KEYS: 1}), {CLICKS: 5, KEYS: 1})
        self.assertEqual(added({CLICKS: MOST}, {CLICKS: 1}), {CLICKS: MOST}, "capped")
        self.assertEqual(counts_text({KEYS: 2, CLICKS: 1, "secret": 9}),
                         '{"clicks": 1, "keys": 2}')  # fmt: skip


class UsageServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.path = Path(self._dir.name) / DATABASE_NAME
        self.day = THURSDAY
        self.open()
        self.addCleanup(lambda: self.book.close())

    def open(self) -> None:
        self.database = Database(self.path)
        self.book = Book(self.database, clock=lambda: self.day)

    def rows(self) -> list[tuple[str, str]]:
        return [
            (row[0], row[1])
            for row in self.database.connection.execute("SELECT day, counts FROM usage")
        ]

    def test_counts_wait_in_memory_then_save_once_a_day_per_device(self) -> None:
        usage = self.book.usage
        for _ in range(3):
            usage.count(CLICKS)
        usage.count(KEYS, 5)
        self.assertEqual(self.rows(), [], "not saved yet")
        self.assertEqual(usage.totals(), {CLICKS: 3, KEYS: 5})
        usage.save()
        usage.count(CLICKS)
        usage.save()
        self.assertEqual(self.rows(), [(THURSDAY.isoformat(), '{"clicks": 4, "keys": 5}')])
        self.day += timedelta(days=1)
        usage.count(CLICKS)
        usage.save()
        self.assertEqual(len(self.rows()), 2, "a row a day")
        self.assertEqual(usage.days()[THURSDAY], {CLICKS: 4, KEYS: 5})
        self.assertEqual(usage.totals(), {CLICKS: 5, KEYS: 5})

    def test_closing_the_book_saves_what_s_waiting(self) -> None:
        self.book.usage.count(VISITS, 2)
        self.book.close()
        self.open()
        self.assertEqual(self.book.usage.totals(), {VISITS: 2})

    def test_unknown_counters_and_nothing_aren_t_counted(self) -> None:
        self.assertIsNone(self.book.usage.count("secret"))
        self.assertIsNone(self.book.usage.count(CLICKS, 0))
        self.assertEqual(self.book.usage.totals(), {})

    def test_milestones_start_higher_for_small_things(self) -> None:
        usage = self.book.usage
        found = [usage.count(OPENS) for _ in range(10)]
        self.assertEqual([o.milestones[0].text for o in found if o], ["10 times opened"])
        self.assertIsNone(usage.count(CLICKS, 10), "ten clicks are nothing to cheer")
        reached = usage.count(CLICKS, 990)
        assert reached is not None
        self.assertEqual(reached.milestones[0].text, "1,000 clicks")
        self.assertIsNotNone(usage.count(MINUTES, 100))

    def test_numbers_show_what_s_done_in_the_app(self) -> None:
        self.book.usage.count(CLICKS, 1234)
        self.book.usage.count(KEYS, 1)
        self.book.usage.count(MINUTES, 75)
        self.book.usage.save()
        self.day += timedelta(days=1)
        self.book.usage.count(CLICKS, 6)
        numbers = self.book.numbers.numbers()
        self.assertEqual(numbers.busiest_clicks, (1234, THURSDAY))
        section = next(s for s in number_sections(self.book) if s.heading == words.IN_THE_APP)
        shown = dict(section.lines)
        self.assertRegex(shown["Clicks"], r"^1,240 clicks .* most in a day: 1,234, Thu 17 Dec$")
        self.assertRegex(shown["Keys pressed"], r"^1 key ")
        self.assertRegex(shown["Times opened"], r"open 1 h 15 min$")


class CountingOffTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        root = Path(self._dir.name)
        self.books = []
        for name in ("desktop", "phone"):
            (root / name).mkdir()
            book = Book(Database(root / name / DATABASE_NAME), clock=lambda: THURSDAY)
            self.addCleanup(book.close)
            self.books.append(book)

    def test_off_counts_nothing_new_keeps_what_s_counted_and_says_so(self) -> None:
        desktop, _phone = self.books
        desktop.usage.count(CLICKS, 5)
        desktop.usage.set_counting(False)
        self.assertEqual(desktop.usage.totals(), {CLICKS: 5}, "saved, and kept")
        self.assertIsNone(desktop.usage.count(CLICKS, 995), "no milestone either")
        self.assertEqual(desktop.usage.totals(), {CLICKS: 5})
        section = next(s for s in number_sections(desktop) if s.heading == words.IN_THE_APP)
        self.assertEqual(section.lines[-1], ("Counting", f"Off  ·  {words.COUNTING_OFF}"))
        desktop.usage.set_counting(True)
        desktop.usage.count(CLICKS)
        self.assertEqual(desktop.usage.totals(), {CLICKS: 6})
        section = next(s for s in number_sections(desktop) if s.heading == words.IN_THE_APP)
        self.assertNotIn("Counting", dict(section.lines))

    def test_off_on_one_device_is_off_on_both(self) -> None:
        desktop, phone = self.books
        phone.usage.set_counting(False)
        desktop.merge(phone.changes_since())
        self.assertFalse(desktop.usage.counting)
        self.assertIsNone(desktop.usage.count(KEYS))
        self.assertEqual(desktop.usage.totals(), {})


class UsageSyncTests(unittest.TestCase):
    """Each device keeps its own rows; syncing brings the other's, and the totals add up."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        root = Path(self._dir.name)
        self.books = []
        for name in ("desktop", "phone"):
            (root / name).mkdir()
            book = Book(Database(root / name / DATABASE_NAME), clock=lambda: THURSDAY)
            self.addCleanup(book.close)
            self.books.append(book)

    def test_both_devices_counts_add_up_after_syncing(self) -> None:
        desktop, phone = self.books
        desktop.usage.count(CLICKS, 30)
        phone.usage.count(CLICKS, 12)
        phone.usage.count(VISITS, 2)
        self.assertEqual(phone.merge(desktop.changes_since()).rejected, 0, "saved before sending")
        desktop.merge(phone.changes_since())
        for book in self.books:
            self.assertEqual(book.usage.totals(), {CLICKS: 42, VISITS: 2})
        desktop.usage.count(CLICKS, 8)
        phone.merge(desktop.changes_since())
        self.assertEqual(phone.usage.totals()[CLICKS], 50, "the newer row takes its place")

    def test_a_row_can_t_take_another_device_s_place(self) -> None:
        desktop, phone = self.books
        desktop.usage.count(CLICKS, 5)
        desktop.usage.save()
        theirs = f"{desktop.device}@{THURSDAY.isoformat()}"
        stamp = "9" * 13 + "-0000-" + phone.device
        forged = [
            Change("usage", theirs, stamp, {"device": phone.device, "day": THURSDAY.isoformat(),
                                            "counts": '{"clicks": 999}', "created_at": "x",
                                            "updated_at": "x"}),
            Change("usage", f"{phone.device}@2026-13-45", stamp,
                   {"device": phone.device, "day": "2026-13-45", "counts": "{}",
                    "created_at": "x", "updated_at": "x"}),
            Change("usage", f"{phone.device}@{THURSDAY}", stamp,
                   {"device": phone.device, "day": THURSDAY.isoformat(),
                    "counts": "x" * 5000, "created_at": "x", "updated_at": "x"}),
        ]  # fmt: skip
        self.assertEqual(desktop.merge(forged).rejected, len(forged))
        self.assertEqual(desktop.usage.totals(), {CLICKS: 5})

    def test_damaged_counts_from_another_device_are_harmless(self) -> None:
        desktop, phone = self.books
        day = THURSDAY.isoformat()
        stamp = "9" * 13 + "-0000-" + phone.device
        data = {"device": phone.device, "day": day, "counts": '{"clicks": "lots", "keys": 4}',
                "created_at": "x", "updated_at": "x"}  # fmt: skip
        desktop.merge([Change("usage", f"{phone.device}@{day}", stamp, data)])
        self.assertEqual(desktop.usage.totals(), {KEYS: 4})
        desktop.numbers.numbers()  # and Numbers still shows


class UpgradeTests(unittest.TestCase):
    def test_a_schema_18_profile_opens_and_counts(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / DATABASE_NAME
            raw = sqlite3.connect(path)
            raw.executescript(FIXTURE.read_text(encoding="utf-8"))
            raw.close()
            database = Database(path)
            book = Book(database, clock=lambda: THURSDAY)
            try:
                version = database.connection.execute("PRAGMA user_version").fetchone()[0]
                self.assertEqual(version, SCHEMA_VERSION)
                self.assertTrue(book.tasks.find("Stretch"), "what was there is still there")
                book.usage.count(OPENS)
                book.usage.save()
                self.assertEqual(book.usage.totals(), {OPENS: 1})
                kinds = {change.kind for change in book.changes_since()}
                self.assertIn("usage", kinds)
            finally:
                book.close()


class PhoneCounterTests(unittest.TestCase):
    def test_taps_are_counted_as_they_pass_and_go_on_unchanged(self) -> None:
        from numbergoup.ui_mobile.views.app_parts.counting import PhoneCounter

        companion = mock.MagicMock()
        companion.count.return_value = None
        page = mock.MagicMock()
        got: list[tuple[int, str, Any]] = []

        async def dispatch(control_id: int, name: str, data: Any) -> None:
            got.append((control_id, name, data))

        page.session.dispatch_event = dispatch
        announced: list[object] = []
        counter = PhoneCounter(companion, announced.append)
        counter.watch(page)
        for name in ("click", "change", "tap", "focus"):
            asyncio.run(page.session.dispatch_event(7, name, "data"))
        self.assertEqual([n for _id, n, _data in got], ["click", "change", "tap", "focus"])
        self.assertEqual(companion.count.call_args_list, [mock.call(CLICKS)] * 2)
        companion.count.return_value = "a milestone"
        counter.count(VISITS)
        self.assertEqual(announced, ["a milestone"])


class DesktopCounterTests(unittest.TestCase):
    def test_clicks_keys_and_windows_are_counted_once_each(self) -> None:
        try:
            from PySide6.QtCore import QEvent, QPointF, Qt
            from PySide6.QtGui import QKeyEvent, QMouseEvent, QWindow
            from PySide6.QtWidgets import QApplication, QDialog, QWidget

            from numbergoup.ui_qt.main_window.counting import UsageCounter
        except ImportError:  # (no Qt here)
            self.skipTest("PySide6 isn't installed")
        app = QApplication.instance() or QApplication([])
        usage = mock.MagicMock()
        usage.count.return_value = None
        window = QWidget()
        self.addCleanup(window.deleteLater)
        counter = UsageCounter(window, usage, lambda *_shown: None)
        counter.start()
        self.addCleanup(counter.stop)
        native = QWindow()
        press = QMouseEvent(
            QEvent.Type.MouseButtonPress, QPointF(1, 1), QPointF(1, 1),
            Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
        )  # fmt: skip
        app.sendEvent(native, press)
        app.sendEvent(window, press)  # reaching a widget after its window isn't counted again
        key = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_A, Qt.KeyboardModifier.NoModifier, "a")
        held = QKeyEvent(
            QEvent.Type.KeyPress, Qt.Key.Key_A, Qt.KeyboardModifier.NoModifier, "a", True
        )
        app.sendEvent(native, key)
        app.sendEvent(native, held)
        dialog = QDialog()
        self.addCleanup(dialog.deleteLater)
        dialog.show()
        dialog.close()
        counted = [call.args[0] for call in usage.count.call_args_list]
        self.assertEqual(counted, [OPENS, CLICKS, KEYS, VISITS])
        counter.stop()
        usage.save.assert_called()


if __name__ == "__main__":
    unittest.main()
