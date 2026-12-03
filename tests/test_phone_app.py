"""Tests for the phone app (``ui_mobile``): the companion, its screens' data, and the screens.

The desktop's server and discovery responder run here on localhost, so the
phone's pairing and syncing go over a real (local) network.
"""

from __future__ import annotations

import os
import sys
import tempfile
import threading
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import flet as ft
except ImportError:  # the phone UI is optional on the desktop
    ft = None  # type: ignore[assignment]

from numbergoup.domain.errors import UserError
from numbergoup.domain.rarity import Rarity
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.service.replica import BookReplica
from numbergoup.sync.discovery import Responder, find, find_pairing
from numbergoup.sync.server import SyncServer
from numbergoup.ui_mobile.companion import COMPUTER_SETTING, Companion, parse_address
from numbergoup.ui_mobile.paths import OVERRIDE_VARIABLE, phone_data_dir
from numbergoup.ui_mobile.today import TodayTask, records_of, today_of
from numbergoup.vault import ScryptCost

TODAY = date(2026, 12, 3)
PASSWORD = "correct horse battery"  # a test profile's password
QUICK = ScryptCost(n=2**10)
LOCAL = "127.0.0.1"
DISHES = "Do the dishes"


class Ticks:
    """A shared wall clock that moves on a millisecond every time it's read."""

    def __init__(self) -> None:
        self.millis = 1_800_000_000_000
        self._lock = threading.Lock()

    def __call__(self) -> int:
        with self._lock:
            self.millis += 1
            return self.millis


class CompanionTests(unittest.TestCase):
    """A phone pairs with a desktop over localhost, then uses and syncs the profile."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)  # last: after everything is closed
        self.root = Path(self._dir.name)
        patcher = mock.patch("numbergoup.domain.clock.wall_millis", Ticks())
        patcher.start()
        self.addCleanup(patcher.stop)
        self.desktop_store = ProfileStore(self.root / "desktop", cost=QUICK)
        database, _code = self.desktop_store.create("Allo", PASSWORD)
        self.addCleanup(database.close)
        self.database = database
        self.profile_id = self.desktop_store.profiles()[0].id
        self.desktop = Book(database, clock=lambda: TODAY)
        self.synced = threading.Event()
        self.server = SyncServer(
            BookReplica(self.desktop, self.profile_id, "Desktop"),
            host=LOCAL,
            port=0,
            on_synced=lambda _result: self.synced.set(),
        )
        self.server.start()
        self.addCleanup(self.server.stop)
        self.offer = None
        self.responder = Responder(
            self.profile_id, self.server.port, host=LOCAL, port=0,
            pairing=lambda: self.offer is not None and not self.offer.expired,
        )  # fmt: skip
        self.responder.start()
        self.addCleanup(self.responder.stop)
        self.phone = Companion(
            self.root / "phone", name="Pixel", cost=QUICK, clock=lambda: TODAY,
            targets=(LOCAL,), find_port=self.responder.port, find_seconds=1.0,
        )  # fmt: skip
        self.addCleanup(self.phone.lock)

    def show_code(self) -> str:
        self.offer = self.server.offer_pairing(
            lambda: self.desktop_store.link_bundle(self.profile_id, self.database)
        )
        return self.offer.code

    def pair_and_unlock(self) -> None:
        profile = self.phone.pair(self.show_code().lower())
        self.assertEqual(profile.name, "Allo")
        self.phone.unlock(profile.id, PASSWORD)

    def test_pairing_finds_the_computer_by_its_code(self) -> None:
        self.assertEqual(self.phone.profiles(), [])
        self.pair_and_unlock()
        self.assertEqual(self.phone.profile.id, self.profile_id)  # type: ignore[union-attr]
        today = self.phone.today()
        self.assertEqual(today.level, 1)
        self.assertTrue(today.daily, "starter tasks show up")

    def test_pairing_problems_are_explained(self) -> None:
        with self.assertRaisesRegex(UserError, "10 letters"):
            self.phone.pair("ABC")
        with self.assertRaisesRegex(UserError, "showing a code"):
            self.phone.pair("ABCDE-FGHJK")  # no code is showing
        self.show_code()
        with self.assertRaisesRegex(UserError, "works only once"):
            self.phone.pair("ABCDE-FGHJK")  # the wrong code uses it up
        self.assertEqual(self.phone.profiles(), [])

    def test_a_typed_address_is_asked_directly(self) -> None:
        profile = self.phone.pair(self.show_code(), address=f" {LOCAL} ")
        self.assertEqual(profile.id, self.profile_id)

    def test_using_the_profile_and_syncing_both_ways(self) -> None:
        self.pair_and_unlock()
        changes: list[None] = []
        self.phone.changed = lambda: changes.append(None)
        self.desktop.journal.add(TODAY, "written on the desktop")
        dishes = self.desktop.tasks.find(DISHES)[0].task
        self.phone.complete(dishes.id)
        self.phone.add_journal("first")
        self.phone.add_journal("second")
        self.phone.quick_add("Water the plants")
        today = self.phone.today()
        self.assertEqual(today.journal, ["first", "second"])
        self.assertIn(DISHES, [item.title for item in today.done])
        self.assertIn("Water the plants", [item.title for item in today.daily])
        self.assertEqual(len(changes), 4, "each change is reported, so it can sync soon")

        result = self.phone.sync()
        self.assertTrue(self.synced.wait(10))
        self.assertGreaterEqual(result.received, 1)
        self.assertEqual(
            sorted(e.text for e in self.desktop.journal.entries_on(TODAY)),
            ["first", "second", "written on the desktop"],
        )
        self.assertTrue(self.desktop.tasks.find(DISHES)[0].done_today)
        self.assertIn("written on the desktop", self.phone.today().journal)

        self.phone.undo(dishes.id)
        self.assertNotIn(DISHES, [item.title for item in self.phone.today().done])

    def test_sync_falls_back_to_the_last_address_that_worked(self) -> None:
        self.pair_and_unlock()
        remembered = self.phone._with_book(lambda book: book.setting(COMPUTER_SETTING, ""))
        self.assertEqual(remembered, f"{LOCAL}:{self.server.port}", "kept from pairing")
        self.responder.stop()  # the broadcast goes unanswered now
        self.phone.sync()
        self.server.stop()
        with self.assertRaisesRegex(
            UserError, "Couldn't reach the computer at .+ Open Number Go Up there"
        ):
            self.phone.sync()

    def test_an_unlinked_phone_is_told(self) -> None:
        self.pair_and_unlock()
        self.phone.sync()
        self.assertTrue(self.synced.wait(10), "the desktop has finished with its database")
        self.desktop.unlink(self.phone._with_book(lambda book: book.device))
        with self.assertRaisesRegex(UserError, "unlinked"):
            self.phone.sync()

    def test_screens_need_an_unlocked_profile(self) -> None:
        with self.assertRaisesRegex(UserError, "Unlock"):
            self.phone.today()
        with self.assertRaisesRegex(UserError, "Unlock"):
            self.phone.sync()
        self.pair_and_unlock()
        self.phone.lock()
        self.assertIsNone(self.phone.profile)
        with self.assertRaises(UserError):
            self.phone.records()


class DiscoveryTests(unittest.TestCase):
    def test_only_a_computer_showing_a_code_answers_for_pairing(self) -> None:
        showing = threading.Event()
        responder = Responder("0123456789abcdef", 4747, host=LOCAL, port=0,
                              pairing=showing.is_set)  # fmt: skip
        responder.start()
        self.addCleanup(responder.stop)
        ask = {"targets": (LOCAL,), "port": responder.port, "timeout": 0.5}
        self.assertIsNone(find_pairing(**ask))
        showing.set()
        self.assertEqual(find_pairing(**ask), (LOCAL, 4747, "0123456789abcdef"))
        self.assertIsNone(find("fedcba9876543210", **ask), "another profile isn't taken")


class ScreenDataTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        store = ProfileStore(Path(self._dir.name), cost=QUICK)
        database, _code = store.create("Allo", PASSWORD)
        self.book = Book(database, clock=lambda: TODAY)
        self.addCleanup(self.book.close)

    def test_today_lists_what_is_left_then_what_is_done(self) -> None:
        dishes = self.book.tasks.find(DISHES)[0].task
        before = today_of(self.book)
        self.assertEqual(before.done, [])
        self.book.tasks.log(dishes.id)
        self.book.journal.add(TODAY, "a bullet")
        after = today_of(self.book)
        self.assertEqual([item.title for item in after.done], [DISHES])
        self.assertNotIn(DISHES, [item.title for item in after.daily])
        self.assertEqual(after.journal, ["a bullet"])
        self.assertEqual(after.done_count, 1)
        self.assertGreater(after.xp_today, 0)

    def test_records_read_as_lines(self) -> None:
        self.book.tasks.log(self.book.tasks.find(DISHES)[0].task.id)
        lines = dict(records_of(self.book))
        self.assertEqual(lines["Tasks logged"], "1")
        self.assertTrue(lines["Best day (tasks)"].startswith("1 task  "))

    def test_addresses_and_data_folder(self) -> None:
        self.assertEqual(parse_address("192.168.1.20"), ("192.168.1.20", None))
        self.assertEqual(parse_address(" 192.168.1.20:47474 "), ("192.168.1.20", 47474))
        for bad in ("", "a b", "host:99999", "host:"):
            with self.assertRaises(UserError, msg=bad):
                parse_address(bad)
        with mock.patch.dict(os.environ, {OVERRIDE_VARIABLE: self._dir.name}):
            self.assertEqual(phone_data_dir(), Path(self._dir.name))


@unittest.skipIf(ft is None, "Flet isn't installed")
class ScreenTests(unittest.TestCase):
    """The screens build from a profile without a phone (the page is a stand-in)."""

    def setUp(self) -> None:
        from numbergoup.palette import LIGHT

        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.companion = Companion(Path(self._dir.name), cost=QUICK, clock=lambda: TODAY)
        self.addCleanup(self.companion.lock)
        self.toasts: list[str] = []
        companion, toasts = self.companion, self.toasts

        class Host:
            page = mock.MagicMock()
            colours = LIGHT
            sounds = mock.MagicMock()

            def __init__(self) -> None:
                self.companion = companion
                self.shown: list[str] = []

            def toast(self, message: str, *, error: bool = False) -> None:
                toasts.append(message)

            def attempt(self, work):  # type: ignore[no-untyped-def]
                try:
                    work()
                except UserError as error:
                    toasts.append(str(error))
                    return False
                return True

            def in_background(self, work, done, failed=lambda: None):  # type: ignore[no-untyped-def]
                done(work())

            def show_login(self, message: str = "", profile_id: str = "") -> None:
                self.shown.append("login")

            def show_link(self) -> None:
                self.shown.append("link")

            def show_main(self) -> None:
                self.shown.append("main")

        self.host = Host()

    def texts(self, control: object) -> list[str]:
        found: list[str] = []

        def walk(node: object) -> None:
            if isinstance(node, ft.Text) and isinstance(node.value, str):
                found.append(node.value)
            for name in ("content", "controls", "title", "trailing"):
                child = getattr(node, name, None)
                for item in child if isinstance(child, list) else [child]:
                    if item is not None and not isinstance(item, str):
                        walk(item)

        walk(control)
        return found

    def test_welcome_then_login_then_today_and_records(self) -> None:
        from numbergoup.ui_mobile.views.link_view import link_screen
        from numbergoup.ui_mobile.views.login_view import login_screen
        from numbergoup.ui_mobile.views.records_view import RecordsScreen
        from numbergoup.ui_mobile.views.today_view import TodayScreen

        welcome = self.texts(login_screen(self.host))
        self.assertTrue(any("works alongside" in t for t in welcome), welcome)
        self.assertIn("Link to a computer", self.texts(link_screen(self.host)))

        database, _code = self.companion.store.create("Allo", PASSWORD)
        database.close()
        login = login_screen(self.host)
        self.assertIn("Allo", self.texts(login))

        # The profile just linked (or locked) is chosen, not always the first.
        second, _code = self.companion.store.create("Zed", PASSWORD)
        second.close()
        zed = next(p.id for p in self.companion.profiles() if p.name == "Zed")
        for wanted, expected in (("", self.companion.profiles()[0].id), (zed, zed)):
            screen = login_screen(self.host, "", wanted)
            assert isinstance(screen, ft.Container)
            column = screen.content
            assert isinstance(column, ft.Column)
            picker = next(c for c in column.controls if isinstance(c, ft.Dropdown))
            self.assertEqual(picker.value, expected)

        allo = next(p.id for p in self.companion.profiles() if p.name == "Allo")
        self.companion.unlock(allo, PASSWORD)

        today = TodayScreen(self.host)
        today.refresh()
        shown = self.texts(today.control)
        self.assertTrue(any(t.startswith("Level 1") for t in shown), shown)
        self.assertIn("DAILY", shown)
        dishes = next(i for i in self.companion.today().daily if i.title == DISHES)
        today._charge(dishes)
        today._complete(dishes)
        self.assertTrue(self.toasts[-1].startswith(f"{DISHES}: +"), self.toasts)
        played = [c.args[0] for c in self.host.sounds.play.call_args_list]
        self.assertEqual(played[0], f"charge_{dishes.rarity.value}")
        self.assertIn(played[1], ("complete", "level_up"))
        self.assertEqual(self.companion.sound_settings(), (True, 100))
        self.companion.set_sound(False)
        self.assertEqual(self.companion.sound_settings(), (False, 100))
        self.assertIn("DONE TODAY", self.texts(today.control))
        today.add_field.value = ""
        today._quick_add()
        self.assertIn("A task", self.toasts[-1], "an empty task is explained")

        records = RecordsScreen(self.host)
        records.refresh()
        self.assertIn("Tasks logged", self.texts(records.control))

    def test_messages(self) -> None:
        from numbergoup.domain.progress import Outcome
        from numbergoup.domain.skills import Skill
        from numbergoup.sync.session import SyncResult
        from numbergoup.ui_mobile.views.app import sync_text
        from numbergoup.ui_mobile.views.hold import hold_row, subtitle
        from numbergoup.ui_mobile.views.today_view import outcome_text

        item = TodayTask(1, "Run", Rarity.RARE, 40, 3, False)
        self.assertEqual(subtitle(item), "Rare  ·  +40 XP  ·  ▲ 3")
        outcome = Outcome({Skill.STRENGTH: 40}, 0, [], 8, [])
        self.assertEqual(outcome_text(item, outcome), "Run: +40 XP  ·  Level 8!")
        self.assertEqual(
            sync_text(SyncResult("x", "Desk", 0, 0, 0)), "Synced with Desk: nothing new."
        )
        self.assertEqual(
            sync_text(SyncResult("x", "Desk", 2, 3, 0)), "Synced with Desk: 3 in, 2 out."
        )
        self.assertIsInstance(
            hold_row(mock.MagicMock(), item, self.host.colours, print, print), ft.Control
        )


if __name__ == "__main__":
    unittest.main()
