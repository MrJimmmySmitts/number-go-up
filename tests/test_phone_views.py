"""Tests for the phone's screens in use: linking, unlocking, holding a task, Today, the app shell.

The page is a stand-in (see ``phone_fakes``); nothing here needs a phone.
"""

from __future__ import annotations

import asyncio
import os
import sys
import tempfile
import threading
import unittest
from dataclasses import replace
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest import mock

from checks import present
from remember_fakes import MemoryKeys

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import flet as ft
    from phone_fakes import FakeHost, find, fire, lines, texts, walk

    from numbergoup.ui_mobile.views.places import GAMES, QUEST_BOARD, RECORDS
except ImportError:  # the phone UI is optional on the desktop
    ft = None  # type: ignore[assignment]

from sealbox.keys import ScryptCost

from numbergoup.domain.errors import UserError
from numbergoup.domain.rarity import Rarity
from numbergoup.games.cabinets import Cabinet
from numbergoup.pocket.today import TodayTask
from numbergoup.profiles import Profile
from numbergoup.sync.session import SyncResult
from numbergoup.ui_mobile.companion import Companion
from numbergoup.wording.numbers import COUNTING_ON

TODAY = date(2026, 12, 3)
PASSWORD = "correct horse battery"  # a test profile's password
QUICK = ScryptCost(n=2**10)
DISHES = "Do the dishes"


@unittest.skipIf(ft is None, "Flet isn't installed")
class PhoneTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.companion = Companion(Path(self._dir.name), cost=QUICK, clock=lambda: TODAY)
        self.addCleanup(self.companion.lock)
        self.host = FakeHost(self.companion)

    def make_profile(self, name: str = "Allo") -> str:
        self.companion.create(name, PASSWORD)  # made on the phone: it gets the starters
        self.companion.lock()
        return next(p.id for p in self.companion.profiles() if p.name == name)


class LinkAndLoginTests(PhoneTestCase):
    def test_linking_then_being_sent_to_unlock(self) -> None:
        from numbergoup.ui_mobile.views.link_view import link_screen

        linked = Profile("0123456789abcdef", "Desk", "2026-12-03T09:00:00")
        wrong = UserError("That code didn't work.")
        with mock.patch.object(self.companion, "pair", side_effect=[wrong, linked]) as pair:
            screen = link_screen(self.host)
            code = find(screen, ft.TextField, label="Code from the computer")
            button = find(screen, ft.FilledButton)
            code.value = "WRONG"
            button.on_click(None)
            self.assertFalse(button.disabled, "a failed link can be tried again")
            self.assertTrue(self.host.toasts, "the problem is shown")
            code.value = "ABCDE-FGHJK"
            code.on_submit(None)
        pair.assert_called_with("ABCDE-FGHJK", "")
        kind, message, profile_id = self.host.shown[-1]
        self.assertEqual((kind, profile_id), ("login", linked.id))
        self.assertIn("Desk is on this phone now", message)

    def test_unlocking_the_chosen_profile(self) -> None:
        from numbergoup.ui_mobile.views.login_view import login_screen

        self.make_profile("Allo")
        zed = self.make_profile("Zed")
        screen = login_screen(self.host, "Welcome back")
        self.assertIn("Welcome back", texts(screen))
        picker = find(screen, ft.Dropdown)
        picker.on_select(SimpleNamespace(control=SimpleNamespace(value=zed)))
        password = find(screen, ft.TextField, label="Password")
        button = find(screen, ft.FilledButton)
        password.value = "not the password"
        button.on_click(None)
        self.assertFalse(button.disabled)
        self.assertIsNone(self.companion.profile)
        password.value = PASSWORD
        password.on_submit(None)
        self.assertEqual(self.host.shown[-1], ("main",))
        self.assertEqual(present(self.companion.profile).id, zed)


class HoldRowTests(PhoneTestCase):
    def setUp(self) -> None:
        super().setUp()
        from numbergoup.ui_mobile.views.hold import hold_row

        self.item = TodayTask(1, "Run", Rarity.COMMON, 10, 0, False)
        self.events: list[str] = []
        self.row = hold_row(
            self.host.page,
            self.item,
            self.host.colours,
            lambda item: self.events.append(f"done {item.title}"),
            lambda: self.events.append("too soon"),
            on_press=lambda item: self.events.append(f"press {item.title}"),
            on_let_go=lambda: self.events.append("let go"),
        )
        self.ring = find(self.row, ft.ProgressRing)
        self.ring.update = mock.Mock()  # not on a real page
        self.row.content.update = mock.Mock()  # type: ignore[method-assign,union-attr]  # no page

    def charge(self, *clock: float) -> None:
        """Run the charge the last press started, with ``time.monotonic`` reading ``clock``."""
        from numbergoup.ui_mobile.views import hold

        coroutine, press = self.host.page.run_task.call_args.args
        frozen = mock.Mock(monotonic=mock.Mock(side_effect=list(clock)))
        with (
            mock.patch.object(hold, "time", frozen),
            mock.patch.object(hold, "FRAME_SECONDS", 0),
        ):
            asyncio.run(coroutine(press))

    def test_holding_until_full_completes(self) -> None:
        fire(self.row.on_tap_down)
        self.charge(0.0, 0.1, 100.0)
        self.assertEqual(self.ring.value, 1)
        self.assertEqual(self.events, ["press Run", "done Run"])
        fire(self.row.on_tap_up)  # letting go after it's done changes nothing
        self.assertEqual(self.events, ["press Run", "done Run"])

    def test_letting_go_early_or_scrolling_away(self) -> None:
        fire(self.row.on_tap_down)
        self.ring.value = 0.4
        fire(self.row.on_tap_up)
        self.assertEqual(self.ring.value, 0)
        self.assertEqual(self.events, ["press Run", "let go", "too soon"])
        self.charge(0.0)  # the old charge sees it was let go, and stops
        self.assertEqual(self.ring.value, 0)
        fire(self.row.on_tap_up)  # a tap up with an empty ring says nothing
        self.assertEqual(self.events[-1], "let go")
        fire(self.row.on_tap_down)
        fire(self.row.on_tap_cancel)
        self.assertEqual(self.events[-1], "let go")
        self.assertEqual(self.ring.value, 0)


class TownSquareScreenTests(PhoneTestCase):
    def setUp(self) -> None:
        super().setUp()
        from numbergoup.ui_mobile.views.square_view import TownSquareScreen

        self.companion.unlock(self.make_profile(), PASSWORD)
        self.today = TownSquareScreen(self.host)
        self.today.refresh()

    def test_journal_quick_add_and_undo(self) -> None:
        self.today.journal_field.value = "Walked the dogs"
        self.today._add_journal()
        self.assertIn("•  Walked the dogs", texts(self.today.control))
        self.assertEqual(self.today.journal_field.value, "")
        self.companion._with_book(  # a bullet under it, as written on the computer
            lambda book: book.journal.add(
                book.today(), "the long way", book.journal.entries_on(book.today())[0].id, 1
            )
        )
        self.today.refresh()
        self.assertIn("\u2002\u2002\u2002◦  the long way", texts(self.today.control))
        self.today.add_field.value = "Juggle three balls"
        self.today._quick_add()
        self.assertEqual(self.host.toasts, [], "it arrives lit on the board instead")
        self.assertIn("Juggle three balls", texts(self.today.control))
        from numbergoup.pocket.words import subtitle

        juggle = next(i for i in self.companion.today().daily if i.title == "Juggle three balls")
        self.assertIn(subtitle(juggle), lines(self.today.control), "each row shows its coin")
        dishes = next(i for i in self.companion.today().daily if i.title == DISHES)
        self.today._complete(dishes)
        self.assertEqual(self.host.shown, [("coin",)], "the top bar's coin changes")
        undo = find(self.today.control, ft.TextButton, content="Undo")
        undo.on_click(None)
        lit = self.host.colours.primary_soft
        self.assertEqual(self.today.fresh.rows[("task", dishes.task_id)].bgcolor, lit, "back, lit")
        self.host.sounds.undo.assert_called_once()
        self.assertEqual(self.host.shown, [("coin",)] * 2, "and back")

    def test_rows_show_their_stats_and_the_character_shows_each_level(self) -> None:
        import flet.canvas as cv

        from numbergoup.domain.skills import Skill
        from numbergoup.pocket.words import subtitle

        today = self.companion.today()
        self.assertEqual(set(present(today.stats)), set(Skill))
        shown = texts(self.today.control)
        for skill in Skill:
            self.assertIn(f"{skill.short} 1", shown)
        dishes = next(i for i in today.daily if i.title == DISHES)
        self.assertTrue(dishes.skills)
        self.assertIn(" ".join(skill.short for skill in dishes.skills), subtitle(dishes))
        self.assertIn(dishes.category.glyph, shown, "its category's picture")
        canvas = find(self.today.control, cv.Canvas)
        self.assertTrue(canvas.shapes, "the emblems are drawn")

    def test_a_plain_completion_and_a_failed_one(self) -> None:
        from numbergoup.domain.progress import Outcome
        from numbergoup.pocket.words import outcome_text

        item = TodayTask(1, "Run", Rarity.RARE, 40, 0, False)
        plain = Outcome(40, 4, 0, None, [])
        self.assertEqual(outcome_text(item, plain), "Run: +40 XP  ·  +🪙 4", "XP and coin")
        unpaid = Outcome(40, 0, 0, None, [])
        self.assertEqual(outcome_text(item, unpaid), "Run: +40 XP", "no coin, no mention")
        self.assertEqual(item.coin, 6, "a rare task's coin, as on the desktop")
        with mock.patch.object(self.companion, "complete", side_effect=UserError("Gone.")):
            self.today._complete(item)
        self.assertEqual(self.host.toasts[-1], "Gone.")
        self.host.sounds.stop.assert_called()
        self.assertEqual(self.host.shown, [], "no coin changed")
        self.today._too_soon()
        self.assertIn("Keep holding", self.host.toasts[-1])

    def test_everything_done_says_so(self) -> None:
        empty = replace(self.companion.today(), daily=[], duties=[])
        with mock.patch.object(self.companion, "today", return_value=empty):
            self.today.refresh()
        self.assertIn("Everything's done for today.", texts(self.today.control))


class SoundOutputTests(PhoneTestCase):
    def test_plays_loaded_sounds_at_the_set_volume(self) -> None:
        from numbergoup.sound import SoundPlayer
        from numbergoup.ui_mobile.views.sound_output import FletOutput

        files = SoundPlayer(Path(self._dir.name) / "sounds", output=mock.Mock()).files()
        page = mock.MagicMock()
        output = FletOutput(page, [*files, Path(self._dir.name) / "missing.wav"])
        output.set_gain(3.0)
        self.assertEqual(output._gain, 1.0, "never louder than generated")
        output.set_gain(0.25)
        output.play(Path("not loaded.wav"))
        page.run_task.assert_not_called()
        with mock.patch("flet_audio.Audio.update"):
            output.play(files[0])
        self.assertEqual(present(output._playing).volume, 0.25)
        self.assertEqual(page.run_task.call_args.args[0], present(output._playing).play)
        playing = present(output._playing)
        output.stop()
        self.assertEqual(page.run_task.call_args.args[0], playing.pause)
        output.stop()  # nothing playing: fine
        self.assertIsNone(output._playing)


class PhoneAppTests(PhoneTestCase):
    def setUp(self) -> None:
        super().setUp()
        from numbergoup.ui_mobile.views import app
        from numbergoup.ui_mobile.views.app_parts import syncing

        patcher = mock.patch.object(syncing, "AutoSync")
        self.auto_sync = patcher.start()
        self.addCleanup(patcher.stop)
        self.page = mock.MagicMock()
        self.page.navigation_bar = None
        self.app = app.PhoneApp(self.page, self.companion)
        self.shown = lambda: texts(self.app._body.content)

    def test_a_remembered_profile_opens_at_start_until_locked(self) -> None:
        keys = MemoryKeys()
        profile_id = self.make_profile()
        self.companion.use_device_keys(keys)
        self.companion.unlock(profile_id, PASSWORD, remember=True)
        self.companion.lock()
        self.app.in_background = lambda work, done, failed=None: done(work())  # type: ignore[method-assign]
        self.app.start()
        self.assertEqual(present(self.companion.profile).id, profile_id)
        self.assertIsNotNone(self.page.appbar)
        self.app.lock()
        self.assertIsNone(self.companion.profile)
        self.assertEqual(keys.kept, {})
        self.assertIn("Locked. Remember me is off on this phone.", self.shown())
        self.app.start()
        self.assertIsNone(self.companion.profile, "the password is asked again")

    def test_a_secret_found_says_each_line_once(self) -> None:
        from numbergoup.domain.milestones import Milestone, Size
        from numbergoup.domain.progress import Outcome
        from numbergoup.ui_mobile.views import app

        self.page.session.dispatch_event = mock.AsyncMock()  # a tap passes on through it
        phone = app.PhoneApp(self.page, self.companion)  # counting this page's taps
        self.companion.unlock(self.make_profile(), PASSWORD)
        phone.show_main()
        streak = Milestone("Ten days in a row", Size.SMALL, streak=True)
        found = Outcome(0, 0, 0, None, [], milestones=(streak,), secrets=("Echo: Twice.",))
        with mock.patch.object(self.companion, "take_found", return_value=[found]):
            asyncio.run(self.page.session.dispatch_event(1, "click", None))
        dialog = self.page.show_dialog.call_args.args[0]
        self.assertEqual(dialog.title.value, "SECRET FOUND  ·  STREAK")
        self.assertEqual(texts(dialog.content), ["Echo: Twice.", "Ten days in a row"])

    def test_leaving_magical_locks_takes_its_tours_cover_off_every_screen(self) -> None:
        self.page.overlay = []
        self.companion.unlock(self.make_profile(), PASSWORD)
        self.app.show_main()
        self.app.show_game(Cabinet.MINES)
        self.assertEqual(len(self.page.overlay), 1, "a first play is toured")
        self.app.show_main()
        self.assertEqual(self.page.overlay, [])
        self.app.show_game(Cabinet.MINES)
        self.assertEqual(self.page.overlay, [], "only once")
        self.app.show_game(Cabinet.MINES, tour=True)
        self.assertEqual(len(self.page.overlay), 1, "asked for")
        self.app.show_main()

    def test_a_bad_remembered_key_falls_back_to_the_login(self) -> None:
        keys = MemoryKeys()
        profile_id = self.make_profile()
        self.companion.use_device_keys(keys)
        self.companion.unlock(profile_id, PASSWORD, remember=True)
        self.companion.lock()
        keys.kept[profile_id] = b"too short"
        self.app.in_background = lambda work, done, failed=None: done(work())  # type: ignore[method-assign]
        self.app.start()
        self.assertIsNone(self.companion.profile)
        self.assertTrue(any("Remember me was turned off" in t for t in self.shown()))

    def test_starts_at_login_then_main_then_locks(self) -> None:
        from numbergoup.ui_mobile.views.quest_board_view import NO_QUESTS_HERE
        from numbergoup.ui_mobile.views.quests_view import SUBTITLE

        profile_id = self.make_profile()
        self.app.start()
        self.assertIn("Allo", self.shown())
        self.companion.unlock(profile_id, PASSWORD)
        self.app.start()
        self.assertIsNotNone(self.page.appbar)
        self.assertTrue(any(t.startswith("Level 1") for t in self.shown()))
        self.auto_sync.return_value.now.assert_called_once_with()
        coin_row = self.page.appbar.actions[0]
        self.assertEqual(coin_row.controls[0].data, "coin", "the coin's picture in the top bar")
        coin = coin_row.controls[1]
        self.assertEqual(coin.value, "0", "and what there is to spend")
        dishes = next(i for i in self.companion.today().daily if i.title == DISHES)
        self.companion.complete(dishes.task_id)
        self.app.go(QUEST_BOARD)
        self.assertIn(NO_QUESTS_HERE, self.shown(), "the Quest Board")
        self.app.go(GAMES)
        self.assertIn(SUBTITLE, self.shown())
        self.assertNotEqual(coin.value, "0", "redrawn with each tab")
        self.app.go(RECORDS)
        self.assertIn("Tasks logged", self.shown())
        self.app._tab(9)  # no such tab: it stays on Play's Records
        self.assertIn("Tasks logged", self.shown())
        self.page.navigation_bar.on_change(
            SimpleNamespace(control=SimpleNamespace(selected_index=0))
        )
        self.assertTrue(any(t.startswith("Level 1") for t in self.shown()))
        self.app.lock()
        self.assertIsNone(self.companion.profile)
        self.assertIsNone(self.page.appbar)
        self.app.show_coin()  # no profile, no coin: nothing to show
        self.auto_sync.return_value.stop.assert_called_once()
        self.app.show_link()
        self.assertIn("Link to a computer", self.shown())

    def test_the_bottom_bar_has_one_short_word_per_tab(self) -> None:
        # Two-word labels wrapped onto a second line and pushed their icons off centre.
        profile_id = self.make_profile()
        self.companion.unlock(profile_id, PASSWORD)
        self.app.start()
        tabs = self.page.navigation_bar.destinations
        self.assertEqual(len(tabs), len(self.app._screens))
        for tab in tabs:
            self.assertNotIn(" ", tab.label)
            self.assertLessEqual(len(tab.label), 8, tab.label)
            self.assertTrue(tab.tooltip, "the full name")
            self.assertNotEqual(tab.icon, tab.selected_icon, "outlined, then filled")
        self.assertEqual(len(tabs), 5, "Material 3: at most five")
        self.assertTrue(tabs[0].tooltip.startswith("Town Square"))

    def test_a_tap_on_a_screen_leaves_its_holder_alone(self) -> None:
        # Flet's AnimatedSwitcher builds what it holds with a new key each time
        # it is redrawn (a tap, a toast, the coin), so the list went to the top.
        from numbergoup.pocket.board import WEEKLY

        profile_id = self.make_profile()
        self.companion.unlock(profile_id, PASSWORD)
        self.app.start()
        holder = self.app._body.content
        square = self.app._screens[0]
        assert isinstance(holder, ft.Container)
        self.assertIs(holder.content, square.control, "held, never the switcher's own")
        switch = find(square.control, ft.SegmentedButton, data="list")
        switch.selected = [WEEKLY]
        fire(switch.on_change)
        self.app._redraw()  # (as when a sync brings something in)
        self.app.toast("Done: a toast comes and goes")
        self.app.show_coin()
        self.assertIs(self.app._body.content, holder, "the same holder: the place is kept")
        self.assertNotIn(
            "AnimatedSwitcher", [type(n).__name__ for n in walk(self.app._body)], "never"
        )
        self.assertEqual(holder.opacity, 1, "faded in")
        self.app._tab(1)
        self.assertIsNot(self.app._body.content, holder, "another tab: a new one, faded in")

    def test_sync_messages_and_the_app_going_away_and_back(self) -> None:
        self.app.sync()  # no profile open: nothing to do
        self.companion.unlock(self.make_profile(), PASSWORD)
        self.app.show_main()
        auto = self.auto_sync.return_value
        self.app.sync()
        auto.now.assert_called_with(asked=True)
        mark = self.app._sync_mark
        assert mark is not None
        self.assertIs(self.page.appbar.actions[2], mark.button, "in the top bar")
        with mock.patch.object(self.app, "toast") as toast:
            self.app._sync_started(True)
            self.assertTrue(mark.syncing, "the arrows turn instead of a Syncing… pop-up")
            self.app._synced(SyncResult("x", "Desk", 0, 0, 0), True)
            self.app._sync_started(False)
            self.app._synced(SyncResult("x", "Desk", 0, 2, 0), False)
            self.assertFalse(mark.syncing)
            self.assertIn("Synced with Desk: 2 in, 0 out.", str(mark.button.tooltip))
            self.app._sync_failed(OSError("No route"), False)
            toast.assert_not_called()  # quiet when it synced by itself, and when it worked
            self.app._sync_failed(OSError("No route"), True)
            self.assertEqual(toast.call_args.args[0], "No route", "a problem still says why")
            self.assertEqual(mark.button.icon, ft.Icons.SYNC_PROBLEM)
        for state, expected in (
            (ft.AppLifecycleState.RESUME, "now"),
            (ft.AppLifecycleState.PAUSE, "flush"),
            (ft.AppLifecycleState.HIDE, "flush"),
        ):
            auto.reset_mock()
            self.app._lifecycle(mock.Mock(state=state))
            getattr(auto, expected).assert_called_once()
        self.app.stop_syncing()
        self.app._lifecycle(mock.Mock(state=ft.AppLifecycleState.RESUME))
        auto.now.assert_not_called()

    def test_the_counting_tick_follows_a_sync(self) -> None:
        self.companion.unlock(self.make_profile(), PASSWORD)
        self.app.show_main()

        def counting_item() -> Any:
            items = self.page.appbar.actions[-1].items
            return next(item for item in items if item.content == COUNTING_ON)

        self.assertTrue(counting_item().checked)
        # The computer turned it off, and a sync brought that in.
        self.companion._with_book(lambda book: book.usage.set_counting(False))
        self.app._synced(SyncResult("x", "Desk", 0, 1, 0), False)
        self.assertFalse(counting_item().checked)

    def test_about(self) -> None:
        from numbergoup.domain.about import VERSION

        self.companion.unlock(self.make_profile(), PASSWORD)
        self.app.show_main()
        items = {item.content: item for item in self.page.appbar.actions[-1].items}
        items["About"].on_click(None)
        dialog = self.page.show_dialog.call_args.args[0]
        self.assertEqual(dialog.title.value, f"Number Go Up {VERSION}")
        self.assertTrue(any("All rights reserved" in text for text in texts(dialog.content)))
        dialog.actions[0].on_click(None)
        self.page.pop_dialog.assert_called_once()
        self.page.appbar.actions[-1].items[0].on_click(None)  # Add to a computer
        self.assertIn("Add to a computer", self.shown())
        self.assertIsNone(self.page.appbar)
        self.app.show_create()
        self.assertIn("Create a profile", self.shown())

    def test_the_sound_button(self) -> None:
        self.companion.unlock(self.make_profile(), PASSWORD)
        self.app.show_main()
        button = self.page.appbar.actions[1]  # after the coin
        self.assertTrue(button.tooltip.startswith("Sound on · Tavern pack"), button.tooltip)
        button.on_click(SimpleNamespace(control=button))
        self.assertTrue(button.tooltip.startswith("Sound off"), button.tooltip)
        self.assertFalse(self.companion.sound_settings()[0])
        with mock.patch.object(self.app._sounds, "play") as play:
            button.on_click(SimpleNamespace(control=button))
        play.assert_called_once_with("complete")
        with mock.patch.object(self.companion, "set_sound", side_effect=UserError("Locked.")):
            button.on_click(SimpleNamespace(control=button))
        self.assertTrue(button.tooltip.startswith("Sound on"), "unchanged when it wasn't saved")
        with (
            mock.patch.object(self.app._sounds, "play") as play,
            mock.patch.object(self.app, "toast") as toast,
        ):
            button.on_long_press(SimpleNamespace(control=button))
        play.assert_called_once_with("complete")
        self.assertIn("Tavern", toast.call_args.args[0], "only Tavern is won at level 1")
        with mock.patch.object(
            self.companion, "next_sound_pack", side_effect=UserError("Locked.")
        ):
            button.on_long_press(SimpleNamespace(control=button))
        with mock.patch.object(self.companion, "sound_settings", side_effect=OSError("disk")):
            self.app._start_sounds()
        self.assertFalse(self.app._sounds.enabled)

    def test_attempts_toasts_and_background_work(self) -> None:
        from numbergoup.ui_mobile.views.app_parts.core import problem_text

        self.assertTrue(self.app.attempt(lambda: None))
        self.assertFalse(self.app.attempt(self.raise_user_error))
        snack = self.page.show_dialog.call_args.args[0]
        self.assertEqual(snack.content.value, "Nope.")
        self.assertEqual(snack.bgcolor, self.app.colours.red)
        self.assertEqual(problem_text(KeyError("x")), "Something went wrong: 'x'")
        finished = threading.Event()
        results: list[object] = []

        def collect(result: object) -> None:
            results.append(result)
            finished.set()

        def failed() -> None:
            collect("failed")

        self.app.in_background(lambda: 7, collect)
        self.assertTrue(finished.wait(5))
        finished.clear()
        self.app.in_background(
            self.raise_user_error,
            results.append,
            failed,
        )
        self.assertTrue(finished.wait(5))
        self.assertEqual(results, [7, "failed"])
        from numbergoup.palette import DEFAULT_THEME

        self.assertIs(self.app.colours, DEFAULT_THEME)

    @staticmethod
    def raise_user_error() -> None:
        raise UserError("Nope.")

    def test_main_keeps_one_companion_for_the_process(self) -> None:
        from numbergoup.ui_mobile.views import app

        self.addCleanup(app._shared.clear)
        self.addCleanup(app._apps.clear)

        def lock_all() -> None:
            for companion in app._shared:
                companion.lock()

        self.addCleanup(lock_all)
        first = mock.MagicMock()
        first.get_device_info = mock.AsyncMock(side_effect=RuntimeError("no info"))
        with mock.patch.object(app, "phone_data_dir", return_value=Path(self._dir.name) / "p"):
            asyncio.run(app.main(first))
            self.assertEqual(app._shared[0].name, "Phone")
            old = app._apps[0]
            second = mock.MagicMock()
            asyncio.run(app.main(second))
        self.assertEqual(len(app._shared), 1)
        self.assertIsNot(app._apps[0], old)
        second.get_device_info.assert_not_called()


if __name__ == "__main__":
    unittest.main()
