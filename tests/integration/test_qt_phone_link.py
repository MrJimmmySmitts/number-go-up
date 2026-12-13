"""Tests for linking phones from the desktop (Qt): the runner, the QR code and the window.

The desktop's window runs here, offscreen, listening on localhost; the phone's
side runs on a background thread while the Qt event loop is pumped.
"""

from __future__ import annotations

import os
import socket
import sys
import tempfile
import threading
import time
import unittest
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # the tests' helpers
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # the app

try:
    from PySide6.QtWidgets import QApplication, QLabel, QPushButton
    from qt_fakes import qt_app
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from checks import present
from sealbox.keys import ScryptCost

from numbergoup.domain.clock import new_device_id
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.service.replica import BookReplica
from numbergoup.storage.database import Database
from numbergoup.sync.client import pair_with, sync_with
from numbergoup.sync.handshake import RefusedError
from numbergoup.sync.pairing import Invite, normalise_code

PASSWORD = "correct horse battery"  # a test profile's password
QUICK = ScryptCost(n=2**10)
LOCAL = "127.0.0.1"
WAIT = 15.0


class Ticks:
    """A shared wall clock that moves on a millisecond every time it's read."""

    def __init__(self) -> None:
        self.millis = 1_800_000_000_000
        self._lock = threading.Lock()

    def __call__(self) -> int:
        with self._lock:
            self.millis += 1
            return self.millis


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class QtTestCase(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def pump_until(self, condition: Callable[[], bool], what: str) -> None:
        """Run the event loop until ``condition`` holds."""
        deadline = time.monotonic() + WAIT
        while not condition():
            self.assertLess(time.monotonic(), deadline, f"timed out waiting for {what}")
            self.app.processEvents()
            time.sleep(0.005)

    def in_background(self, work: Callable[[], Any]) -> Any:
        """Run ``work`` on another thread, pumping the event loop until it's done."""
        box: dict[str, Any] = {}

        def target() -> None:
            try:
                box["result"] = work()
            except BaseException as error:  # noqa: BLE001 - handed back to the test
                box["error"] = error

        thread = threading.Thread(target=target, daemon=True)
        thread.start()
        self.pump_until(lambda: not thread.is_alive(), "the background work")
        if "error" in box:
            raise box["error"]
        return box.get("result")


class RunnerTests(QtTestCase):
    def setUp(self) -> None:
        from numbergoup.ui_qt.runner import UiRunner

        self.runner = UiRunner()

    def test_work_from_another_thread_runs_on_the_ui_thread(self) -> None:
        ui_thread = threading.get_ident()
        ran_on = self.in_background(lambda: self.runner(threading.get_ident))
        self.assertEqual(ran_on, ui_thread)
        self.assertEqual(self.runner(lambda: 7), 7, "on the UI thread it just runs")

    def test_errors_come_back_to_the_caller(self) -> None:
        def broken() -> None:
            raise ValueError("no")

        with self.assertRaisesRegex(ValueError, "no"):
            self.in_background(lambda: self.runner(broken))

    def test_closing_drops_waiting_work_without_waiting_for_it(self) -> None:
        from numbergoup.ui_qt.runner import RunnerClosedError

        ran = []
        outcome: list[BaseException] = []

        def worker() -> None:
            try:
                self.runner(lambda: ran.append(True))
            except RunnerClosedError as error:
                outcome.append(error)

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        time.sleep(0.2)  # it's waiting: the event loop isn't running
        self.runner.close()
        thread.join(2)
        self.assertFalse(thread.is_alive())
        self.assertEqual(len(outcome), 1)
        self.app.processEvents()
        self.assertEqual(ran, [], "dropped work never runs")
        with self.assertRaises(RunnerClosedError):
            self.runner(lambda: None)


class QrTests(QtTestCase):
    def test_the_code_has_its_finder_patterns_and_blanks(self) -> None:
        from numbergoup.ui_qt.widgets.qr_code import QrCode, qr_matrix

        text = Invite("192.168.1.20", 47474, "0123456789abcdef", "ABCDEFGHJK").to_text()
        matrix = qr_matrix(text)
        size = len(matrix)
        self.assertTrue(all(len(row) == size for row in matrix))
        for top, left in ((0, 0), (0, size - 7), (size - 7, 0)):
            ring = [matrix[top][left + i] for i in range(7)] + [matrix[top + 3][left + 3]]
            self.assertTrue(all(ring), "each corner has a finder square")
        self.assertEqual(qr_matrix(text), matrix)
        widget = QrCode()
        widget.set_text(text)
        self.assertEqual(widget.text, text)
        widget.grab()  # paints without error
        widget.set_text("")
        widget.grab()


class LinkWindowTests(QtTestCase):
    def setUp(self) -> None:
        from numbergoup.ui_qt.app import MainWindow
        from numbergoup.ui_qt.phone_link import PhoneLink

        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)  # last: after everything is closed
        self.root = Path(self._dir.name)
        patcher = mock.patch("numbergoup.domain.clock.wall_millis", Ticks())
        patcher.start()
        self.addCleanup(patcher.stop)
        self.store = ProfileStore(self.root / "desktop", cost=QUICK)
        database, _code = self.store.create("Allo", PASSWORD)
        self.database = database
        self.profile_id = self.store.profiles()[0].id
        self.assertEqual(database.profile_id, self.profile_id)

        def link(window: MainWindow) -> PhoneLink:
            return PhoneLink(
                window.book,
                self.profile_id,
                lambda: self.store.link_bundle(self.profile_id, database),
                prepare=window.save_pending,
                name="Desktop",
                host=LOCAL,
                port=0,
                find_port=0,
                parent=window,
            )

        self.window = MainWindow(Book(database), link)
        self.addCleanup(self.close_window)
        self.window.show()
        self.app.processEvents()

    def close_window(self) -> None:
        if self.window.isVisible():
            self.window.close()
        self.app.processEvents()

    def button(self, parent: Any, text: str) -> QPushButton:
        return next(
            b
            for b in parent.findChildren(QPushButton)
            if b.isVisible() and b.text().endswith(text)
        )

    def open_link_window(self) -> Any:
        link = present(self.window.title_bar).settings.link_action
        self.assertIsNotNone(link, "Settings offers Link a phone")
        assert link is not None
        link.trigger()
        self.app.processEvents()
        window = present(self.window.link_window)
        self.assertIsNotNone(window)
        return window

    def invite(self, window: Any) -> Invite:
        invite = Invite.parse(window.qr.text)
        self.assertEqual(normalise_code(window.code.text()), invite.code)
        return invite

    def pair_phone(self, folder: str = "phone") -> tuple[ProfileStore, Database]:
        window = self.window.link_window or self.open_link_window()
        bundle = self.in_background(lambda: pair_with(self.invite(window), "Pixel"))
        phone_store = ProfileStore(self.root / folder, cost=QUICK)
        phone_store.add_linked(bundle)
        phone = phone_store.unlock(bundle.profile_id, PASSWORD)
        self.addCleanup(phone.close)
        return phone_store, phone

    def status(self) -> str:
        return next(
            w.text() for w in self.window.findChildren(QLabel) if w.objectName() == "status"
        )

    # ----- the tests -----

    def test_nothing_listens_until_there_is_a_phone(self) -> None:
        self.assertFalse(self.window.phone_link.running)
        window = self.open_link_window()
        self.assertTrue(self.window.phone_link.running)
        self.assertTrue(window.qr.text.startswith("NGU1 "))
        self.assertIn("Works once, for 5:00", window.countdown.text())

    def test_a_phone_pairs_syncs_and_shows_in_the_list(self) -> None:
        window = self.open_link_window()
        old_code = window.qr.text
        self.button(window, "New code").click()
        self.assertNotEqual(window.qr.text, old_code)

        _phone_store, phone = self.pair_phone()
        self.pump_until(lambda: "Pixel has the profile" in window.message.text(), "pairing")
        self.assertEqual(window.qr.text, "", "the code is used up")
        phone_book = Book(phone)
        phone_book.journal.add(phone_book.today(), "from the phone")
        replica = BookReplica(phone_book, self.profile_id, "Pixel")
        port = self.window.phone_link.port
        result = self.in_background(lambda: sync_with(LOCAL, port, replica))
        self.assertGreaterEqual(result.sent, 1)
        self.pump_until(lambda: self.status().startswith("Synced with Pixel"), "the status")
        self.assertIn(f"{result.sent} in", self.status())
        today = self.window.book.today()
        self.assertEqual(
            [e.text for e in self.window.book.journal.entries_on(today)], ["from the phone"]
        )
        self.app.processEvents()  # new rows show once the layout runs
        rows = [w.text() for w in window.findChildren(QLabel) if w.isVisible()]
        self.assertIn("Pixel", rows)
        self.assertTrue(any(t.startswith("Last synced") for t in rows), rows)

        device = phone_book.device
        self.assertTrue(any(device[:6] in t for t in rows), "the row shows a short device id")

        window.unlink(self.window.book.linked_devices()[0], confirm=False)
        self.assertEqual(self.window.book.linked_devices(), [])
        self.app.processEvents()
        texts = [w.text() for w in window.findChildren(QLabel) if w.isVisible()]
        self.assertIn("Unlinked phones", texts)
        self.assertIn("Pixel", texts, "the unlinked phone is listed by name")
        with self.assertRaisesRegex(RefusedError, "Let it sync again"):
            self.in_background(lambda: sync_with(LOCAL, port, replica))

        self.button(window, "Let it sync again").click()  # the same copy, kept on the phone
        self.app.processEvents()
        self.assertEqual(self.window.book.unlinked_phones(), [])
        phone_book.journal.add(phone_book.today(), "after the unlink")
        result = self.in_background(lambda: sync_with(LOCAL, port, replica))
        self.assertGreaterEqual(result.sent, 1)
        self.assertIn(
            "after the unlink", [e.text for e in self.window.book.journal.entries_on(today)]
        )

    def test_phones_with_the_same_name_are_told_apart(self) -> None:
        window = self.open_link_window()
        book = self.window.book
        older, newer = new_device_id(), new_device_id()
        for device, when in ((older, "2026-12-01T09:00:00"), (newer, "2026-12-12T18:30:00")):
            with mock.patch("numbergoup.sync.peers.now_text", return_value=when):
                book.record_sent(device, "Pixel", "")
        window.refresh_devices()
        self.app.processEvents()
        texts = [w.text() for w in window.findChildren(QLabel) if w.isVisible()]
        newest = [t for t in texts if newer[:6] in t]
        oldest = [t for t in texts if older[:6] in t]
        self.assertTrue(newest and "latest" in newest[0], texts)
        self.assertTrue(oldest and "latest" not in oldest[0], texts)

    def test_a_wrong_code_is_reported_and_the_code_is_used_up(self) -> None:
        window = self.open_link_window()
        invite = self.invite(window)
        wrong = Invite(invite.host, invite.port, invite.profile, "ABCDEFGHJK")
        with self.assertRaises(Exception):  # noqa: B017 - any failure will do
            self.in_background(lambda: pair_with(wrong, "Mallory"))
        self.pump_until(lambda: window.message.text() != "", "the failure")
        self.assertEqual(window.message.property("error"), True)
        with self.assertRaises(RefusedError):
            self.in_background(lambda: pair_with(invite, "Pixel"))

    def test_an_expired_code_is_cleared(self) -> None:
        window = self.open_link_window()
        with mock.patch.object(type(self.window.phone_link), "seconds_left", 0.0):
            window._tick()
        self.assertEqual(window.qr.text, "")
        self.assertIn("expired", window.message.text())

    def test_closing_the_link_window_stops_the_code(self) -> None:
        window = self.open_link_window()
        invite = self.invite(window)
        window.close()
        self.app.processEvents()
        self.assertIsNone(self.window.link_window)
        with self.assertRaises(RefusedError):
            self.in_background(lambda: pair_with(invite, "Pixel"))

    def test_a_profile_with_phones_listens_from_the_start_and_stops_on_close(self) -> None:
        phone_store, phone = self.pair_phone()
        replica = BookReplica(Book(phone), self.profile_id, "Pixel")
        port = self.window.phone_link.port
        self.in_background(lambda: sync_with(LOCAL, port, replica))
        self.pump_until(lambda: bool(self.window.book.linked_devices()), "the sync")
        self.window.close()
        self.app.processEvents()
        with self.assertRaises(OSError):
            socket.create_connection((LOCAL, port), timeout=1).close()

        from numbergoup.ui_qt.app import MainWindow
        from numbergoup.ui_qt.phone_link import PhoneLink

        reopened = self.store.unlock(self.profile_id, PASSWORD)

        def link(window: MainWindow) -> PhoneLink:
            return PhoneLink(window.book, self.profile_id, mock.Mock(), host=LOCAL, port=0,
                             find_port=0, parent=window)  # fmt: skip

        self.window = MainWindow(Book(reopened), link)
        self.window.show()
        self.assertTrue(self.window.phone_link.running, "it has a phone, so it listens")
        del phone_store

    def test_a_window_without_a_link_has_no_button(self) -> None:
        from numbergoup.ui_qt.app import MainWindow

        self.window.close()
        self.app.processEvents()
        plain = MainWindow(Book(self.store.unlock(self.profile_id, PASSWORD)))
        self.addCleanup(plain.close)
        plain.show()
        self.assertIsNone(present(plain.title_bar).settings.link_action)


if __name__ == "__main__":
    unittest.main()
