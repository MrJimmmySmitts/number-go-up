"""Tests for what moves on the phone instead of popping up, and the Town Square's widgets.

Rows arriving lit and leaving (``row_motion``), the sync button's states (``sync_mark``),
a task's gain rising off it (``gain_float``), the tabs' screens (``tab_group``,
``places``) and the widgets (``pocket.glance``, ``glance_view``). Each motion is
checked at every Animations level: Reduced moves nothing and Off shows the end at once.
"""

from __future__ import annotations

import dataclasses
import os
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from typing import Any
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import flet as ft
    from phone_fakes import FakeHost, check, fire, lines, texts, walk

    from numbergoup.ui_mobile.views.gain_float import RISE, float_gain
    from numbergoup.ui_mobile.views.glance_view import COFFERS_KEY, COMING_UP, glance_widgets
    from numbergoup.ui_mobile.views.places import (
        CALENDAR,
        COFFERS,
        FULL_VERSION,
        JOURNAL,
        NOTES,
        RECORDS,
        SQUARE,
        TABS,
        where,
    )
    from numbergoup.ui_mobile.views.row_motion import Fresh
    from numbergoup.ui_mobile.views.sync_mark import SYNC_TIP, SyncMark
    from numbergoup.ui_mobile.views.tab_group import TabGroup
except ImportError:  # the phone UI is optional on the desktop
    ft = None  # type: ignore[assignment]

from sealbox.keys import ScryptCost

from numbergoup.domain.budget import Flow
from numbergoup.domain.notes import NoteColour
from numbergoup.motion import Motion
from numbergoup.pocket.words import gain_lines
from numbergoup.ui_mobile.companion import Companion

THURSDAY = date(2026, 12, 10)
PASSWORD = "correct horse battery"  # a test profile's password
QUICK = ScryptCost(n=2**10)


class _Opened(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.companion = Companion(Path(self._dir.name), cost=QUICK, clock=lambda: THURSDAY)
        self.addCleanup(self.companion.lock)
        self.companion.create("Allo", PASSWORD)


class GainLinesTests(_Opened):
    def test_what_rises_off_a_task(self) -> None:
        item = self.companion.today().daily[0]
        outcome = dataclasses.replace(
            self.companion.complete(item.task_id),
            xp=40, coin=4, critical=False, character_level_up=None,
            board_cleared=False, first_today=False,
        )  # fmt: skip
        self.assertEqual(gain_lines(outcome), ("+40 XP  ·  +🪙 4",))
        self.assertEqual(gain_lines(dataclasses.replace(outcome, coin=0)), ("+40 XP",))
        marked = dataclasses.replace(
            outcome, critical=True, character_level_up=3, first_today=True
        )
        self.assertEqual(gain_lines(marked)[1], "Critical!  ·  Level 3!  ·  First of the day")
        cleared = dataclasses.replace(outcome, board_cleared=True, first_today=True)
        self.assertEqual(gain_lines(cleared)[1], "Board cleared!", "cleared says more than first")


@unittest.skipIf(ft is None, "Flet isn't installed")
class GainFloatTests(_Opened):
    def test_it_rises_from_the_finger_at_full(self) -> None:
        host = FakeHost(self.companion)
        host.page.width, host.page.height = 400, 800
        layer = float_gain(host, ("+40 XP", "Level 3!"), (200.0, 500.0))
        assert layer is not None
        host.page.overlay.append.assert_called_once_with(layer)
        holder: Any = layer.controls[0]
        self.assertEqual(len(layer.controls), 1)
        self.assertTrue(holder.ignore_interactions, "touches go through to the task")
        self.assertIsNotNone(holder.animate_position)
        self.assertLess(holder.top, 500, "above the finger")
        self.assertEqual(lines(layer), ["+40 XP", "Level 3!"])
        check(layer)
        host.page.run_task.assert_called_once()
        self.assertEqual(host.toasts, [])
        self.assertGreater(RISE, 0)

    def test_it_stays_on_the_screen_and_in_the_middle_with_no_finger(self) -> None:
        host = FakeHost(self.companion)
        host.page.width, host.page.height = 360, 800
        layer = float_gain(host, ("+10 XP",), (0.0, 10.0))
        assert layer is not None
        holder: Any = layer.controls[0]
        self.assertGreaterEqual(holder.left, 0)
        self.assertGreaterEqual(holder.top, 0)
        middle = float_gain(host, ("+10 XP",))
        assert middle is not None
        centred: Any = middle.controls[0]
        self.assertAlmostEqual(centred.left + centred.width / 2, 180)

    def test_reduced_fades_without_moving_and_off_says_it(self) -> None:
        host = FakeHost(self.companion)
        host.motion = Motion.REDUCED
        layer = float_gain(host, ("+10 XP",))
        assert layer is not None
        still: Any = layer.controls[0]
        self.assertIsNone(still.animate_position, "nothing moves at Reduced")
        host.motion = Motion.OFF
        self.assertIsNone(float_gain(host, ("+10 XP", "Level 2!")))
        self.assertEqual(host.toasts, ["+10 XP  ·  Level 2!"], "the words are still seen")


@unittest.skipIf(ft is None, "Flet isn't installed")
class FreshTests(_Opened):
    def test_a_marked_row_arrives_lit_once(self) -> None:
        host = FakeHost(self.companion)
        fresh = Fresh(host)
        fresh.mark(("goal", 1))
        lit = fresh.row(("goal", 1), ft.Text("Holiday"))
        self.assertEqual(lit.bgcolor, host.colours.primary_soft)
        host.page.run_task.assert_called_once()  # (and fades)
        again = fresh.row(("goal", 1), ft.Text("Holiday"))
        self.assertIsNone(again.bgcolor, "only the once")
        self.assertIsNone(fresh.row("other", ft.Text("x")).bgcolor)

    def test_a_row_going_leaves_before_the_redraw(self) -> None:
        host = FakeHost(self.companion)
        fresh = Fresh(host)
        box = fresh.row("gone", ft.Text("Japan"))
        redraws: list[None] = []
        done = fresh.after(lambda: redraws.append(None))
        with mock.patch.object(ft.Container, "update"):
            fresh.going("gone")
            done()
        self.assertEqual((box.opacity, redraws), (0, []), "fading; the redraw waits")
        self.assertIsNotNone(box.offset, "and slides at Full")
        host.page.run_task.assert_called_once()
        fresh.after(lambda: redraws.append(None))()
        self.assertEqual(len(redraws), 1, "with nothing going, it redraws at once")

    def test_off_lights_nothing_and_leaves_at_once(self) -> None:
        host = FakeHost(self.companion)
        host.motion = Motion.OFF
        fresh = Fresh(host)
        fresh.mark("new")
        self.assertIsNone(fresh.row("new", ft.Text("x")).bgcolor)
        redraws: list[None] = []
        fresh.leave("new", lambda: redraws.append(None))
        self.assertEqual(len(redraws), 1)
        host.page.run_task.assert_not_called()

    def test_reduced_fades_without_sliding(self) -> None:
        host = FakeHost(self.companion)
        host.motion = Motion.REDUCED
        fresh = Fresh(host)
        box = fresh.row("row", ft.Text("x"))
        self.assertIsNone(box.animate_offset)
        with mock.patch.object(ft.Container, "update"):
            fresh.leave("row", lambda: None)
        self.assertEqual(box.opacity, 0)
        self.assertIsNone(box.offset)

    def test_a_row_off_the_page_leaves_at_once(self) -> None:
        host = FakeHost(self.companion)
        fresh = Fresh(host)
        fresh.row("row", ft.Text("x"))
        redraws: list[None] = []
        fresh.leave("row", lambda: redraws.append(None))  # (update raises: not on a page)
        self.assertEqual(len(redraws), 1)


@unittest.skipIf(ft is None, "Flet isn't installed")
class SyncMarkTests(unittest.TestCase):
    def make(self, motion: Motion) -> SyncMark:
        from numbergoup.palette import DEFAULT_THEME

        self.page = mock.MagicMock()
        return SyncMark(self.page, DEFAULT_THEME, motion, lambda: None)

    def test_it_turns_while_syncing_then_ticks(self) -> None:
        mark = self.make(Motion.FULL)
        self.assertEqual(mark.button.tooltip, SYNC_TIP)
        mark.started()
        self.assertEqual(mark.turns, 1)
        mark._turned()
        self.assertEqual(mark.turns, 2, "it keeps turning while it syncs")
        mark.done("Synced with Desk: 3 in, 1 out.", 3)
        self.assertEqual(mark.button.icon, ft.Icons.SYNC, "the turn finishes first")
        mark._turned()
        self.assertEqual(mark.button.icon, ft.Icons.CHECK_CIRCLE_OUTLINE)
        self.assertEqual(mark.button.badge, "+3", "what came in")
        self.assertIn("3 in, 1 out", str(mark.button.tooltip))
        self.page.run_task.assert_called_once()  # (back to the arrows after a moment)

    def test_reduced_lights_the_arrows_without_turning(self) -> None:
        for motion in (Motion.REDUCED, Motion.OFF):
            with self.subTest(motion=motion.value):
                mark = self.make(motion)
                self.assertIsNone(mark.button.animate_rotation)
                mark.started()
                self.assertEqual(mark.turns, 0)
                self.assertIsNotNone(mark.button.icon_color)
                mark.done("Synced.", 0)
                self.assertEqual(mark.button.icon, ft.Icons.CHECK_CIRCLE_OUTLINE)
                self.assertIsNone(mark.button.badge, "nothing came in")

    def test_a_failure_shows_only_when_asked(self) -> None:
        mark = self.make(Motion.FULL)
        mark.started()
        mark.failed("No route to the computer.", asked=False)
        self.assertEqual(mark.button.icon, ft.Icons.SYNC, "a background try fails quietly")
        mark._turned()
        self.assertEqual(mark.button.icon, ft.Icons.SYNC, "and doesn't tick")
        mark.failed("No route to the computer.", asked=True)
        self.assertEqual(mark.button.icon, ft.Icons.SYNC_PROBLEM)
        self.assertIn("No route", str(mark.button.tooltip))


class _Screen:
    def __init__(self, name: str) -> None:
        self.control = ft.Text(name)
        self.refreshed = 0

    def refresh(self) -> None:
        self.refreshed += 1


@unittest.skipIf(ft is None, "Flet isn't installed")
class TabGroupTests(_Opened):
    def test_places_are_in_five_tabs(self) -> None:
        self.assertEqual(len(TABS), 5)
        places = [place for tab in TABS for place in tab.places]
        self.assertEqual(len(places), len(set(places)), "each place in one tab")
        self.assertEqual(where(SQUARE), (0, 0))
        self.assertEqual(where(NOTES), (1, 1))
        self.assertEqual(where("nowhere"), (0, 0))
        for tab in TABS:
            self.assertTrue(tab.tip, tab.label)

    def test_a_tab_switches_between_its_screens(self) -> None:
        host = FakeHost(self.companion)
        journal, notes = _Screen("journal"), _Screen("notes")
        group = TabGroup(host, {JOURNAL: journal, NOTES: notes})  # type: ignore[dict-item]
        group.refresh()
        self.assertIs(group.holder.content, journal.control)
        self.assertEqual(len(group.control.controls), 2, "a switch over the screen")
        group.show(NOTES)
        self.assertIs(group.showing, notes)
        self.assertEqual(group.switch.selected, [NOTES])
        self.assertEqual(notes.refreshed, 1)
        group.choose(RECORDS)  # (not one of this tab's: nothing changes)
        self.assertIs(group.showing, notes)
        alone = TabGroup(host, {SQUARE: _Screen("square")})  # type: ignore[dict-item]
        self.assertEqual(len(alone.control.controls), 1, "one screen: no switch")

    def test_a_locked_screen_is_shown_view_only(self) -> None:
        host = FakeHost(self.companion)
        calendar = _Screen("calendar")
        group = TabGroup(host, {CALENDAR: calendar})  # type: ignore[dict-item]
        locked = {FULL_VERSION[CALENDAR]}
        with mock.patch.object(self.companion, "locked_features", return_value=locked):
            group.refresh()
            view_only = group.holder.content
            self.assertIsNot(view_only, calendar.control)
            group.refresh()
            self.assertIs(group.holder.content, view_only, "made once")
        with mock.patch.object(self.companion, "locked_features", return_value=set()):
            group.refresh()
        self.assertIs(group.holder.content, calendar.control, "unlocked: the screen itself")


@unittest.skipIf(ft is None, "Flet isn't installed")
class GlanceTests(_Opened):
    def widgets(self, host: FakeHost) -> list[ft.Control]:
        return glance_widgets(host, self.companion.glance(), lambda: None, Fresh(host))

    def test_a_new_profile_shows_only_what_it_has(self) -> None:
        glance = self.companion.glance()
        self.assertEqual((glance.coming, glance.note, glance.coffers), ((), None, None))
        host = FakeHost(self.companion)
        shown = [t for w in self.widgets(host) for t in texts(w)]
        self.assertNotIn("COFFERS", " ".join(shown), "not until they're used")

    def test_coming_up_the_latest_note_and_the_coffers(self) -> None:
        self.companion.add_event(THURSDAY, "Dentist", "15:30")
        self.companion.add_day_note(THURSDAY + timedelta(days=1), "Book the vet")
        self.companion.add_event(THURSDAY + timedelta(days=3), "Too far off", "")
        self.companion.save_note(None, "Old", ["a"], NoteColour.BLUE)
        self.companion.save_note(None, "Shopping", ["Milk"], NoteColour.GREEN)
        self.companion.add_goal("Bike fund", "500")
        self.companion.record(Flow.INCOME, "Wages", "2400")
        self.companion.record(Flow.SPENDING, "Groceries", "130")
        glance = self.companion.glance()
        self.assertEqual([d.day for d in glance.coming], [THURSDAY, THURSDAY + timedelta(days=1)])
        assert glance.note is not None and glance.coffers is not None
        self.assertEqual(glance.note.title, "Shopping", "the latest")
        self.assertEqual((glance.coffers.money_in, glance.coffers.money_out), (240000, 13000))
        self.assertEqual(glance.coffers.goal and glance.coffers.goal.goal.name, "Bike fund")

        host = FakeHost(self.companion)
        widgets = self.widgets(host)
        shown = [t for w in widgets for t in texts(w)]
        for words in (COMING_UP, "Dentist", "Book the vet", "SHOPPING", "Milk"):
            self.assertTrue(any(words in t for t in shown), words)
        self.assertNotIn("Too far off", shown)
        for widget in widgets:
            check(widget)
        tappable = [n for w in widgets for n in walk(w) if getattr(n, "on_click", None)]
        for node in tappable:
            fire(node.on_click)
        gone_to = {place for kind, place in host.shown if kind == "go"}
        self.assertTrue({CALENDAR, NOTES, COFFERS} <= gone_to, gone_to)

    def test_money_out_from_the_square_lights_the_coffers_card(self) -> None:
        from numbergoup.ui_mobile.views.budget_forms import MoneyForm

        self.companion.add_goal("Bike fund", "500")
        host = FakeHost(self.companion)
        fresh = Fresh(host)
        glance_widgets(host, self.companion.glance(), lambda: None, fresh)
        form = MoneyForm(host, Flow.SPENDING, lambda: None, fresh=fresh, glow=COFFERS_KEY)
        form.category.value, form.amount.value = "Coffee", "5"
        form.form.save()
        glance_widgets(host, self.companion.glance(), lambda: None, fresh)  # (the redraw)
        self.assertEqual(fresh.rows[COFFERS_KEY].bgcolor, host.colours.primary_soft)
        self.assertEqual(host.toasts, [])


if __name__ == "__main__":
    unittest.main()
